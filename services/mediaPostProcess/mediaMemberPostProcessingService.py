"""Validate semantic extraction, compare fingerprints, and persist history."""
from __future__ import annotations

import logging
import math
import sys
from time import perf_counter

import psutil

from utils.hashing import calculate_record_hash
from infrastructure.database.connection import get_db_connection
from repositories.mediaPostProcess import mediaMemberPostProcessRepository as repository


logger = logging.getLogger(__name__)
MAPPING_VERSION = '1.2'  # Internal fingerprint only; not repeated in persisted JSON.


def _process_memory_mib():
    """Return current RSS and the process-lifetime high-water mark in MiB."""
    try:
        memory = psutil.Process().memory_info()
        if sys.platform == 'win32':
            peak_mib = memory.peak_wset / 1024**2
        else:
            import resource
            divisor = 1024**2 if sys.platform == 'darwin' else 1024
            peak_mib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / divisor
        return round(memory.rss / 1024**2, 1), round(peak_mib, 1)
    except (OSError, psutil.Error):
        return None, None


def _normalized_unique(values):
    if not isinstance(values, list):
        raise ValueError('Expected a list')
    if not all(isinstance(value, str) and value.strip() for value in values):
        raise ValueError('Expected nonblank strings')
    return sorted(set(values))


def prepare_members(result, *, title, body, extra_columns=False):
    """Hash semantic names/evidence, not model scores, votes, run IDs or time.

    Mention offsets and evidence sentences ARE semantic: their changes version
    the whole member set. Output order does not affect the hash.
    """
    if not isinstance(result, dict) or result.get('status') != 'COMPLETED':
        raise ValueError('Extraction was not completed successfully')
    if result.get('schemaVersion') != '1.0' or not isinstance(result.get('entities'), list):
        raise ValueError('Incompatible entity extraction schema')
    output, seen = [], set()
    for entity in result['entities']:
        if not isinstance(entity, dict):
            raise ValueError('Invalid entity')
        name, kind = entity.get('memberName'), entity.get('entityType')
        if not isinstance(name, str) or not name.strip() or kind not in ('INDIVIDUAL','ORGANIZATION'):
            raise ValueError('Invalid memberName/entityType')
        aliases = _normalized_unique(entity.get('aliases'))
        grouped = entity.get('groupingEvidence')
        mentions = entity.get('mentions')
        if not isinstance(grouped, list) or not isinstance(mentions, list) or not mentions:
            raise ValueError('Member requires groupingEvidence and at least one mention')
        semantic_mentions = []
        for mention in mentions:
            if not isinstance(mention, dict):
                raise ValueError('Invalid mention')
            field = mention.get('field')
            if field not in ('title','body'):
                raise ValueError('Invalid mention field')
            source = title if field == 'title' else body
            start, end, surface = mention.get('start'), mention.get('end'), mention.get('text')
            if (type(start) is not int or type(end) is not int or not isinstance(surface,str)
                    or not 0 <= start < end <= len(source) or source[start:end] != surface):
                raise ValueError('Mention span does not match full article text')
            sentence = mention.get('evidenceSentence')
            if not isinstance(sentence,str) or not sentence.strip():
                raise ValueError('Missing evidenceSentence')
            semantic_mentions.append({'field':field,'start':start,'end':end,'text':surface,
                                      'evidenceSentence':sentence})
        if not all(isinstance(item, dict) for item in grouped):
            raise ValueError('Invalid groupingEvidence item')
        semantic = {
            'entityType':kind, 'memberName':name,
            'aliases':aliases,
            'mentions': sorted(semantic_mentions, key=calculate_record_hash),
            'groupingEvidence':sorted(grouped, key=calculate_record_hash),
        }
        if 'isAdverseActor' in entity:
            if type(entity['isAdverseActor']) is not bool:
                raise ValueError('isAdverseActor must be a boolean')
            semantic['isAdverseActor'] = entity['isAdverseActor']
        digest = calculate_record_hash(semantic)
        if digest in seen:
            raise ValueError('Duplicate identical entity in one extraction result')
        seen.add(digest)
        # When dedicated columns exist, names/type are kept there (not copied to JSON).
        member_payload = {key:value for key,value in semantic.items()
                          if key not in ('memberName','entityType')} if extra_columns else semantic
        output.append({'hash':digest,'entity_type':kind,'member_name':name,
                       'payload':member_payload})
    return output


def model_manifest(metadata, entity):
    """Keep model identity and per-entity decision evidence together, without training data."""
    extraction = {
        'models': {key: {'name': value['repo'], 'version': value['revision']}
                   for key, value in metadata.get('models', {}).items()},
        **metadata.get('policy', {}),
        'comparison': 'score >= threshold',
        'scoreType': 'model_score',
        'mentions': [],
    }
    for mention in entity['mentions']:
        scores = mention.get('scores', {})
        if (not isinstance(scores, dict) or any(type(v) not in (int, float) or
                not math.isfinite(v) for v in scores.values())):
            raise ValueError('Invalid entity extraction scores')
        extraction['mentions'].append({
            'field': mention['field'], 'start': mention['start'], 'end': mention['end'],
            'votes': mention.get('votes', 0), 'scores': dict(scores),
        })
    result = {'entityExtraction': extraction}
    actor = metadata.get('adverseActor')
    if actor is not None:
        score = entity.get('adverseActorScore')
        if (type(score) not in (int, float) or not math.isfinite(score) or
                type(entity.get('isAdverseActor')) is not bool or
                entity['isAdverseActor'] != (score > actor['threshold'])):
            raise ValueError('Missing or inconsistent adverse actor score')
        result['adverseActor'] = {
            'models': {'svm': {'name': actor['modelVersion'], 'version': actor['modelSha256']}},
            'threshold': actor['threshold'], 'comparison': 'score > threshold',
            'score': score, 'scoreType': 'decision_margin',
            'labelStatus': actor['labelStatus'],
        }
    return result


def input_fingerprint(source, calculation_version):
    return calculate_record_hash({
        'coreId':source['core_id'], 'coreVersion':source['version'],
        'adverseStatus':'SCORED', 'adversePositive':source['positive'],
        'calculationVersion':calculation_version, 'mappingVersion':MAPPING_VERSION,
    })


class MediaMemberPostProcessingService:
    def __init__(self, *, extra_columns, extractor_factory, disabled_dataset_ids=frozenset()):
        self.extra_columns = extra_columns
        self._factory = extractor_factory
        self._extractor = None
        self._disabled_dataset_ids = disabled_dataset_ids

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self._extractor is not None:
            self._extractor.close()

    def _get_extractor(self):
        if self._extractor is None:
            self._extractor = self._factory()
        return self._extractor

    def read(self, vv_media_id):
        with get_db_connection() as db:
            return repository.snapshot(
                db, vv_media_id, disabled_dataset_ids=self._disabled_dataset_ids,
                check_non_adverse_members=True,
            )

    def _persist(self, snapshot, entities, manifest):
        with get_db_connection() as db:
            return repository.save_members(db, snapshot, entities, manifest,
                                           extra_columns=self.extra_columns)

    def prepare(self, snapshot, *, force=False):
        """Return (status, pending_work), with no DB connection during inference."""
        if snapshot['deleted'] or not snapshot['positive']:
            return ('DELETED' if snapshot['deleted'] else 'NON_ADVERSE'), None
        if not (snapshot['title'].strip() or snapshot['body'].strip()):
            raise repository.PendingSource('Positive adverse article has no extractable text')
        extractor = self._get_extractor()
        calculation = extractor.metadata['calculationVersion']
        fingerprint = input_fingerprint(snapshot, calculation)
        if not force:
            with get_db_connection() as db:
                active = repository.current_members(db, snapshot['vv_media_id'])
            # Initial runs are resumable across an implementation-only
            # deployment.  A changed extractor source changes the new
            # calculationVersion, but must not force already-current members
            # to be inferred again.  Explicit reprocess mode still bypasses
            # this branch and recomputes everything requested.
            def same_source(row):
                manifest = row['processor_manifest'] or {}
                return (row['media_record_id'] == snapshot['core_id'] and
                        row['media_version'] == snapshot['version'] and
                        bool(manifest.get('inputKey')))

            if active and all(same_source(row) for row in active):
                return 'ALREADY_PROCESSED', None
        return 'EXTRACT', {'snapshot':snapshot,'fingerprint':fingerprint}

    def expire(self, snapshot):
        if snapshot.get('has_current_members') is False:
            return 'EMPTY_UNCHANGED'

        # Member presence is a hint from the initial read. The write path
        # compares the article and analysis against a fresh locked snapshot.
        expected = {key: value for key, value in snapshot.items() if key != 'has_current_members'}
        return self._persist(expected, [], {'reason':'DELETED' if snapshot['deleted'] else 'NOT_ADVERSE'})

    def extract_and_save_batch(self, pending):
        """Batch inference, then one independent transaction per article."""
        if not pending:
            return []
        outputs = []
        entities_extracted = 0
        gliner2_loads = None
        inference_seconds = None
        before_rss, _ = _process_memory_mib()
        started = perf_counter()
        try:
            extractor = self._get_extractor()
            inputs = [(item['snapshot']['title'], item['snapshot']['body']) for item in pending]
            results = extractor.extract_many(inputs, batch_size=len(inputs))
            if len(results) != len(pending):
                raise ValueError('Entity extraction returned a different number of results')
            inference_seconds = perf_counter() - started
            metadata = extractor.metadata
            gliner2_loads = metadata.get('models', {}).get('gliner25_policy', {}).get('loadCount')
            for item, result in zip(pending, results):
                try:
                    if result.get('calculationVersion') != metadata['calculationVersion']:
                        raise ValueError('Entity extraction calculationVersion changed mid-run')
                    snapshot = item['snapshot']
                    prepared = prepare_members(result, title=snapshot['title'], body=snapshot['body'],
                                               extra_columns=self.extra_columns)
                    entities_extracted += len(prepared)
                    manifest = {
                        'calculationVersion': metadata['calculationVersion'],
                        'inputKey':item['fingerprint'],
                        'analysisId':snapshot['analysis_id'],
                        'analysisSourceVersion':snapshot['analysis_source_version'],
                    }
                    for member, entity in zip(prepared, result['entities']):
                        member['processor_manifest'] = {**manifest, **model_manifest(metadata, entity)}
                    outputs.append((snapshot['vv_media_id'], self._persist(snapshot, prepared, manifest), None))
                except Exception as error:
                    outputs.append((item['snapshot']['vv_media_id'], 'FAILED', error))
            return outputs
        finally:
            duration_seconds = perf_counter() - started
            after_rss, peak_rss = _process_memory_mib()
            completed = sum(error is None for _, _, error in outputs)
            logger.info(
                'Member batch finished: news_in_batch=%d news_completed=%d news_failed=%d '
                'entities_extracted=%d inference_seconds=%s duration_seconds=%.3f '
                'rss_before_mib=%s rss_after_mib=%s process_peak_rss_mib=%s gliner2_loads_total=%s',
                len(pending), completed, len(pending) - completed, entities_extracted,
                round(inference_seconds, 3) if inference_seconds is not None else None,
                duration_seconds, before_rss, after_rss, peak_rss, gliner2_loads,
            )
