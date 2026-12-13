"""Unit tests. No DB/model weights are needed; DB Integration is separate."""
import importlib.util
import sys
import types
from contextlib import nullcontext
from datetime import date
from unittest.mock import Mock

import pytest

# The production modules use psycopg2. Allow pure-logic unit tests in minimal
# CI environments without PostgreSQL's optional runtime packages installed.
if importlib.util.find_spec('psycopg2') is None:
    psycopg2 = types.ModuleType('psycopg2')
    psycopg2.__path__ = []
    extras = types.ModuleType('psycopg2.extras')
    extras.Json = lambda value: value
    extras.RealDictCursor = type('RealDictCursor', (), {})
    pool = types.ModuleType('psycopg2.pool')
    pool.ThreadedConnectionPool = object
    psycopg2.extras, psycopg2.pool = extras, pool
    sys.modules.update({'psycopg2':psycopg2,'psycopg2.extras':extras,'psycopg2.pool':pool})

from services.mediaPostProcess.mediaMemberPostProcessingService import (
    prepare_members, input_fingerprint, MediaMemberPostProcessingService)
from pipelines import mediaMemberPostProcessingPipeline as pipeline
from repositories.mediaPostProcess import mediaMemberPostProcessRepository as repo


def news_result(*, name='Alex', field='title', start=0, evidence='Alex is involved.'):
    return {
        'status':'COMPLETED','schemaVersion':'1.0','calculationVersion':'model-v1',
        'entities':[{'entityType':'INDIVIDUAL','memberName':name,'aliases':['A. Reed','Alex'],
            'groupingEvidence':[{'rule':'acronym'}],
            'mentions':[{'text':'Alex','field':field,'start':start,'end':start+4,
                         'evidenceSentence':evidence,'votes':3,'scores':{'m':0.98},'models':['m']}] }],
        'unresolvedNameLinks':[],
    }


def source(*, version=1, core_id=9001, positive=True):
    return {'vv_media_id':410,'core_id':core_id,'version':version,'deleted':False,
        'analysis_id':500,'analysis_hash':'adverse-hash','analysis_source_version':version,
        'positive':positive,'title':'Alex','body':'Some unrelated body.'}


@pytest.mark.unit
def test_hash_ignores_order_and_model_telemetry():
    first = news_result()
    second = news_result()
    second['entities'][0]['aliases'].reverse()
    second['entities'][0]['mentions'][0].update(votes=2,scores={'m':0.11},models=['n'])
    assert prepare_members(first, title='Alex', body='')[0]['hash'] == (
        prepare_members(second, title='Alex', body='')[0]['hash'])


@pytest.mark.unit
def test_evidence_and_offsets_change_hash():
    first = news_result()
    second = news_result(evidence='Another sentence about Alex.')
    assert prepare_members(first,title='Alex',body='')[0]['hash'] != (
        prepare_members(second,title='Alex',body='')[0]['hash'])
    moved = news_result(field='body',start=0)
    assert prepare_members(first,title='Alex',body='Alex in body')[0]['hash'] != (
        prepare_members(moved,title='Alex',body='Alex in body')[0]['hash'])


@pytest.mark.unit
def test_name_and_entity_type_live_inside_json_for_architect_schema():
    record = prepare_members(news_result(),title='Alex',body='',extra_columns=False)[0]
    assert record['member_name'] == 'Alex'
    assert record['payload']['memberName'] == 'Alex'
    assert record['payload']['entityType'] == 'INDIVIDUAL'
    assert record['payload']['mentions'][0]['evidenceSentence']


@pytest.mark.unit
@pytest.mark.parametrize('value', [
    {'status':'SKIPPED_EMPTY_INPUT','schemaVersion':'1.0','entities':[]},
    {'status':'COMPLETED','schemaVersion':'2','entities':[]},
])
def test_non_completed_or_unknown_contract_never_closes_members(value):
    with pytest.raises(ValueError):
        prepare_members(value,title='Alex',body='')


@pytest.mark.unit
def test_successful_zero_is_valid():
    result = news_result()
    result['entities'] = []
    assert prepare_members(result,title='Alex',body='') == []


@pytest.mark.unit
def test_broken_mention_span_rejected():
    with pytest.raises(ValueError, match='span'):
        prepare_members(news_result(),title='Other title',body='')


@pytest.mark.unit
def test_duplicate_entity_rejected():
    result = news_result()
    result['entities'].append(result['entities'][0].copy())
    with pytest.raises(ValueError, match='Duplicate'):
        prepare_members(result,title='Alex',body='')


@pytest.mark.unit
def test_input_fingerprint_changes_with_core_version_not_summary():
    old = source()
    new = source(core_id=9008, version=2)
    assert input_fingerprint(old,'model-v1') != input_fingerprint(new,'model-v1')
    assert input_fingerprint(old,'model-v1') != input_fingerprint(old,'model-v2')


@pytest.mark.unit
def test_positive_empty_input_is_pending_before_extractor(monkeypatch):
    service = MediaMemberPostProcessingService(extra_columns=False,extractor_factory=lambda:None)
    with pytest.raises(repo.PendingSource):
        service.prepare({**source(), 'title':'', 'body':''})


@pytest.mark.unit
def test_nonadverse_and_deleted_never_start_models(monkeypatch):
    factory = Mock(side_effect=AssertionError('model must not load'))
    service = MediaMemberPostProcessingService(extra_columns=False,extractor_factory=factory)
    assert service.prepare(source(positive=False))[1] is None
    assert service.prepare({'vv_media_id':410,'core_id':9001,'version':1,'deleted':True})[1] is None
    factory.assert_not_called()


@pytest.mark.unit
def test_previously_processed_members_shortcircuit_only_same_input(monkeypatch):
    extractor = Mock(metadata={'calculationVersion':'model-v1'})
    service = MediaMemberPostProcessingService(extra_columns=False,extractor_factory=lambda:extractor)
    monkeypatch.setattr('services.mediaPostProcess.mediaMemberPostProcessingService.get_db_connection',
                        lambda: nullcontext('conn'))
    old = source()
    monkeypatch.setattr(repo,'current_members',lambda db,vv: [{
        'media_record_id':old['core_id'],'media_version':old['version'],
        'processor_manifest':{'inputKey':input_fingerprint(old,'model-v1')}}])
    assert service.prepare(old)[0]=='ALREADY_PROCESSED'
    assert service.prepare(source(version=2,core_id=9008))[0]=='EXTRACT'
    assert service.prepare(old,force=True)[0]=='EXTRACT'


@pytest.mark.unit
def test_validation_of_mode_and_explicit_incremental_date():
    with pytest.raises(ValueError):pipeline.run_media_member_post_processing('incremental')
    with pytest.raises(ValueError):pipeline.run_media_member_post_processing('reprocess')
    with pytest.raises(ValueError):pipeline.run_media_member_post_processing('initial',vv_media_ids=[410])
    with pytest.raises(ValueError):pipeline.run_media_member_post_processing(
        'incremental',effective_date=date(2026,11,20),through_date=date(2026,11,19))


@pytest.mark.unit
def test_incremental_uses_both_delta_and_analysis_feeds(monkeypatch):
    connection = object()
    monkeypatch.setattr(pipeline,'get_db_connection',lambda:nullcontext(connection))
    monkeypatch.setattr(repo, 'find_dataset_ids', Mock(return_value=frozenset()))
    monkeypatch.setattr(repo,'preflight',lambda conn:False)
    monkeypatch.setattr(repo,'scan_bounds',lambda conn:(9999,40,70))
    validation=Mock()
    monkeypatch.setattr(repo,'validate_delta_references',validation)
    read=Mock(side_effect=[[410,411],[]])
    monkeypatch.setattr(repo,'find_incremental_batch',read)
    monkeypatch.setattr(repo,'find_initial_batch',Mock(side_effect=AssertionError('Full core scan forbidden')))
    data={410:source(),411:{**source(core_id=9002), "vv_media_id":411}}
    class FakeService:
        def __init__(self,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*_):pass
        def read(self,vv):return data[vv]
        def prepare(self,row,force=False):return ('NON_ADVERSE',None)
        def expire(self,row):return 'NON_ADVERSE'
    monkeypatch.setattr(pipeline,'MediaMemberPostProcessingService',FakeService)
    result=pipeline.run_media_member_post_processing(
        'incremental',effective_date=date(2026,11,20),batch_size=3)
    assert result['run_status']=='SUCCESS'
    assert result['counts']['scanned']==2
    assert result['counts']['non_adverse']==2
    read.assert_any_call(connection,0,40,70,date(2026,11,20),date(2026,11,20),3)
    validation.assert_called_once()


@pytest.mark.unit
@pytest.mark.parametrize('stage_config', [{}, {'member_post_processing': {}},
                                         {'member_post_processing': {'enabled': True}}])
def test_reprocess_forces_model_even_with_current_members(monkeypatch, stage_config):
    monkeypatch.setattr(pipeline, 'load_media_config', lambda: {'sources': {
        'NEWS': {'source_name': 'Publisher', 'dataset_name': 'News', 'enabled': True, **stage_config},
    }})
    connection = object()
    monkeypatch.setattr(pipeline,'get_db_connection',lambda:nullcontext(connection))
    monkeypatch.setattr(repo,'preflight',lambda conn:False)
    monkeypatch.setattr(repo,'scan_bounds',lambda conn:(9999,40,70))
    extractor=Mock(metadata={'calculationVersion':'model-v1'})
    extractor.extract_many.return_value=[news_result()]
    extractor.close.return_value=None
    monkeypatch.setattr('services.mediaPostProcess.mediaMemberPostProcessingService.get_db_connection',
                        lambda:nullcontext(connection))
    monkeypatch.setattr(repo,'snapshot',lambda conn,vv,**kwargs:source())
    monkeypatch.setattr(repo,'current_members',lambda conn,vv:[])
    saved=Mock(return_value='UNCHANGED')
    monkeypatch.setattr(repo,'save_members',saved)
    result=pipeline.run_media_member_post_processing('reprocess',vv_media_ids=[410],
                         extractor_factory=lambda:extractor)
    assert result['run_status']=='SUCCESS'
    assert result['counts']['unchanged']==1
    assert result['counts']['skipped_disabled']==0
    extractor.extract_many.assert_called_once()
    saved.assert_called_once()

@pytest.mark.unit
@pytest.mark.parametrize('dataset_flags', [
    {'enabled': True, 'member_post_processing': {'enabled': False}},
    {'enabled': False, 'member_post_processing': {'enabled': True}},
    {'enabled': False},
])
@pytest.mark.parametrize(('mode', 'options'), [
    ('initial', {}),
    ('incremental', {'effective_date': date(2026, 11, 20)}),
    ('reprocess', {'all_current': True}),
    ('reprocess', {'vv_media_ids': [410]}),
])
def test_disabled_dataset_skips_analysis_and_member_writes(monkeypatch, mode, options, dataset_flags):
    load_config = Mock(return_value={'sources': {
        'DISABLED': {
            'source_name': 'Publisher A', 'dataset_name': 'News', **dataset_flags,
        },
        'ENABLED': {'source_name': 'Publisher B', 'dataset_name': 'News'},
    }})
    monkeypatch.setattr(pipeline, 'load_media_config', load_config)
    lookup_cursor = Mock()
    lookup_cursor.fetchall.return_value = [(17,)]
    article_cursor = Mock()
    article_cursor.fetchall.return_value = [{
        'id': 9001, 'vv_media_id': 410, 'version_no': 1, 'dataset_id': 17,
        'change_type': 'NEW', 'media_payload': {},
    }]
    connection = Mock()
    connection.cursor.side_effect = [nullcontext(lookup_cursor), nullcontext(article_cursor)]
    monkeypatch.setattr(pipeline, 'get_db_connection', lambda: nullcontext(connection))
    monkeypatch.setattr('services.mediaPostProcess.mediaMemberPostProcessingService.get_db_connection',
                        lambda: nullcontext(connection))
    monkeypatch.setattr(repo, 'preflight', lambda db: False)
    monkeypatch.setattr(repo, 'scan_bounds', lambda db: (9999, 40, 70))
    monkeypatch.setattr(repo, 'validate_delta_references', Mock())
    monkeypatch.setattr(repo, 'find_initial_batch', Mock(side_effect=[[(9001, 410)], []]))
    monkeypatch.setattr(repo, 'find_incremental_batch', Mock(side_effect=[[410], []]))
    save_members = Mock()
    monkeypatch.setattr(repo, 'save_members', save_members)
    extractor_factory = Mock()

    result = pipeline.run_media_member_post_processing(mode, extractor_factory=extractor_factory, **options)

    assert result['run_status'] == 'SUCCESS'
    assert result['counts']['scanned'] == result['counts']['skipped_disabled'] == 1
    assert result['error_count'] == 0
    load_config.assert_called_once_with()
    lookup_cursor.execute.assert_called_once()
    assert lookup_cursor.execute.call_args.args[1] == (['Publisher A'], ['News'])
    article_cursor.execute.assert_called_once()
    assert 'FROM core.media_record WHERE' in article_cursor.execute.call_args.args[0]
    extractor_factory.assert_not_called()
    save_members.assert_not_called()


@pytest.mark.unit
@pytest.mark.parametrize(('mode', 'options'), [
    ('initial', {}),
    ('incremental', {'effective_date': date(2026, 11, 20)}),
    ('reprocess', {'all_current': True}),
    ('reprocess', {'vv_media_ids': [410, 411]}),
])
def test_non_adverse_only_persists_when_members_are_active(monkeypatch, mode, options):
    connection = object()
    monkeypatch.setattr(pipeline, 'get_db_connection', lambda: nullcontext(connection))
    monkeypatch.setattr(
        'services.mediaPostProcess.mediaMemberPostProcessingService.get_db_connection',
        lambda: nullcontext(connection),
    )
    monkeypatch.setattr(repo, 'find_dataset_ids', Mock(return_value=frozenset()))
    monkeypatch.setattr(repo, 'preflight', Mock(return_value=False))
    monkeypatch.setattr(repo, 'scan_bounds', Mock(return_value=(9999, 40, 70)))
    monkeypatch.setattr(repo, 'validate_delta_references', Mock())
    monkeypatch.setattr(repo, 'find_initial_batch', Mock(side_effect=[[(9001, 410), (9002, 411)], []]))
    monkeypatch.setattr(repo, 'find_incremental_batch', Mock(side_effect=[[410, 411], []]))

    inactive = source(positive=False)
    active = {**source(core_id=9002, positive=False), 'vv_media_id': 411}
    monkeypatch.setattr(repo, 'snapshot', Mock(side_effect=[
        {**inactive, 'has_current_members': False},
        {**active, 'has_current_members': True},
    ]))
    save = Mock(return_value='NON_ADVERSE')
    monkeypatch.setattr(repo, 'save_members', save)
    extractor_factory = Mock()

    result = pipeline.run_media_member_post_processing(mode, extractor_factory=extractor_factory, **options)

    assert result['run_status'] == 'SUCCESS'
    assert result['counts']['empty_unchanged'] == result['counts']['non_adverse'] == 1
    save.assert_called_once_with(connection, active, [], {'reason': 'NOT_ADVERSE'}, extra_columns=False)
    extractor_factory.assert_not_called()


@pytest.mark.unit
def test_batch_log_counts_extracted_entities_even_when_one_save_fails(monkeypatch, caplog):
    metadata = {'calculationVersion': 'model-v1', 'models': {'gliner25_policy': {
        'repo': 'test', 'revision': '1', 'loadCount': 1,
    }}}
    extractor = Mock(metadata=metadata)
    extractor.extract_many.return_value = [news_result(), {**news_result(), 'entities': []}]
    service = MediaMemberPostProcessingService(extra_columns=False, extractor_factory=lambda: extractor)
    monkeypatch.setattr(service, '_persist', Mock(side_effect=[RuntimeError('db unavailable'), 'EMPTY_UNCHANGED']))
    memory = Mock(side_effect=[(50.0, 70.0), (60.0, 90.0)])
    monkeypatch.setattr('services.mediaPostProcess.mediaMemberPostProcessingService._process_memory_mib', memory)
    caplog.set_level('INFO')

    results = service.extract_and_save_batch([
        {'snapshot': source(), 'fingerprint': 'first'},
        {'snapshot': {**source(), 'vv_media_id': 411}, 'fingerprint': 'second'},
    ])

    assert [status for _, status, _ in results] == ['FAILED', 'EMPTY_UNCHANGED']
    summaries = [message for message in caplog.messages if message.startswith('Member batch finished:')]
    assert len(summaries) == 1
    assert 'news_in_batch=2 news_completed=1 news_failed=1 entities_extracted=1' in summaries[0]
    assert 'rss_before_mib=50.0 rss_after_mib=60.0 process_peak_rss_mib=90.0 gliner2_loads_total=1' in summaries[0]


@pytest.mark.unit
def test_batch_failure_isolates_one_bad_article(monkeypatch, caplog):
    clock = 0.0

    def advance(seconds):
        nonlocal clock
        clock += seconds

    pages = iter([[(9001, 410), (9002, 411)], []])

    def find_initial_batch(*args):
        advance(3)
        return next(pages)

    connection = object()
    monkeypatch.setattr(pipeline, 'perf_counter', lambda: clock)
    monkeypatch.setattr(pipeline,'get_db_connection',lambda:nullcontext(connection))
    monkeypatch.setattr(repo, 'find_dataset_ids', Mock(return_value=frozenset()))
    monkeypatch.setattr(repo,'preflight',lambda db:False)
    monkeypatch.setattr(repo,'scan_bounds',lambda db:(10000,10,10))
    monkeypatch.setattr(repo, 'find_initial_batch', find_initial_batch)
    data={410:source(),411:{**source(core_id=9002), "vv_media_id":411}}
    class FakeService:
        def __init__(self, **kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*_):pass
        def read(self, vv):
            advance(2)
            return data[vv]
        def prepare(self, row, force=False):
            advance(0.5)
            return 'EXTRACT', {'snapshot': row}
        def extract_and_save_batch(self,tasks):
            advance(100)
            if any(task['snapshot']['vv_media_id']==411 for task in tasks):
                raise ValueError('bad article')
            return [(410,'INSERTED',None)]
    monkeypatch.setattr(pipeline,'MediaMemberPostProcessingService',FakeService)
    with caplog.at_level('INFO', logger=pipeline.__name__):
        result=pipeline.run_media_member_post_processing('initial',batch_size=2)
    assert result['run_status']=='PARTIAL'
    assert result['counts']['inserted']==1
    assert result['counts']['failed']==1
    assert result['errors'][0]['vv_media_id']==411
    summaries = [r.getMessage() for r in caplog.records
                 if r.message.startswith('Member scan timing:')]
    assert len(summaries) == 2
    assert 'phase=before_batch elapsed_seconds=8.000 scanned=2' in summaries[0]
    assert 'candidate_page_seconds=3.000 snapshot_seconds=4.000 prepare_seconds=1.000' in summaries[0]
    assert 'phase=end_of_scan elapsed_seconds=3.000 scanned=0' in summaries[1]
    assert result['duration_seconds'] == 311


@pytest.mark.unit
def test_job_does_not_run_without_advisory_lock(monkeypatch):
    from jobs import mediaMemberPostProcessingJob as job
    class FakeLog:
        def __init__(self,*args,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def stamp(self):return '2026-11-20T12:00:00+00:00'
        def event(self,*args,**kwargs):pass
        def write_block(self,*args,**kwargs):pass
    monkeypatch.setattr(job,'JobLog',FakeLog)
    monkeypatch.setattr(job,'configure_logging',lambda:None)
    monkeypatch.setattr(job,'advisory_job_lock',lambda lock:nullcontext(False))
    run=Mock(side_effect=AssertionError('must not run'))
    monkeypatch.setattr(job,'run_media_member_post_processing',run)
    assert job.main(['--mode','initial'])==2
    run.assert_not_called()


@pytest.mark.unit
def test_job_cli_passes_explicit_date_to_incremental(monkeypatch):
    from jobs import mediaMemberPostProcessingJob as job
    class FakeLog:
        def __init__(self,*args,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def stamp(self):return '2026-11-20T12:00:00+00:00'
        def event(self,*args,**kwargs):pass
        def write_block(self,*args,**kwargs):pass
    monkeypatch.setattr(job,'JobLog',FakeLog)
    monkeypatch.setattr(job,'configure_logging',lambda:None)
    monkeypatch.setattr(job,'advisory_job_lock',lambda lock:nullcontext(True))
    run=Mock(return_value={'run_status':'SUCCESS','counts':{'scanned':0},'duration_seconds':0})
    monkeypatch.setattr(job,'run_media_member_post_processing',run)
    assert job.main(['--mode','incremental','--effective-date','2026-11-20'])==0
    assert run.call_args.kwargs['effective_date']==date(2026,11,20)
