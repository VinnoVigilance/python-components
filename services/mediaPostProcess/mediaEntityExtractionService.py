"""Application entry point for news entity extraction."""

from __future__ import annotations

import hashlib
import json
import math

from intelligence.entityExtraction.contract import EntityExtractionError, ExtractionResult
from intelligence.entityExtraction.extractor import EntityExtractor


class MediaEntityExtractionService:
    def __init__(
        self,
        model_dir=None,
        threads=4,
        *,
        extractor=None,
        actor_classifier=None,
    ):
        self._extractor = (
            extractor
            if extractor is not None
            else EntityExtractor(model_dir, threads)
        )
        from intelligence.adverseActor.classifier import AdverseActorClassifier
        self._actor = actor_classifier if actor_classifier is not None else AdverseActorClassifier()

    def _annotate(self, result, title, body):
        if result.get('calculationVersion') != self._extractor.metadata['calculationVersion']:
            raise EntityExtractionError('Entity extraction calculationVersion changed mid-run')
        if result.get('status') not in ('COMPLETED', 'SKIPPED_EMPTY_INPUT'):
            raise EntityExtractionError('Entity extraction was not completed')
        scores = self._actor.classify_scores(title=title, body=body, entities=result['entities'])
        if (len(scores) != len(result['entities']) or
                any(type(v) not in (int, float) or not math.isfinite(v) for v in scores)):
            raise EntityExtractionError('Invalid adverse actor scores')
        threshold = self._actor.metadata['threshold']
        return {**result, 'calculationVersion':self.metadata['calculationVersion'],
                'entities':[{**entity, 'isAdverseActor':score > threshold,
                             'adverseActorScore':score}
                            for entity, score in zip(result['entities'], scores)]}

    def extract(
        self,
        *,
        title: str | None,
        body: str | None,
    ) -> ExtractionResult:
        result = self._extractor.extract(
            title=title,
            body=body,
        )
        return self._annotate(result, title, body)

    def extract_many(
        self,
        articles,
        *,
        batch_size=32,
    ) -> list[ExtractionResult]:
        articles = list(articles)
        results = self._extractor.extract_many(
            articles,
            batch_size=batch_size,
        )
        if len(results) != len(articles):
            raise ValueError('Entity extraction returned a different number of results')
        return [self._annotate(result, *article) for result, article in zip(results, articles)]

    @property
    def metadata(self):
        metadata = dict(self._extractor.metadata)
        actor_metadata = self._actor.metadata
        version = hashlib.sha256(json.dumps([
            metadata['calculationVersion'], actor_metadata['calculationVersion']
        ]).encode()).hexdigest()
        return {**metadata, 'calculationVersion':version, 'adverseActor':actor_metadata}

    def close(self):
        self._extractor.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
