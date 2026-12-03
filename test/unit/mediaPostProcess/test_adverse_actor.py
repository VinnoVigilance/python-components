"""Precision policy, artifact integrity and final JSON integration (no NER weights/DB)."""
import copy
import json
from unittest.mock import MagicMock, Mock

import numpy as np
import pytest

from intelligence.adverseActor.classifier import AdverseActorClassifier, DEFAULT_MODEL_DIR
from intelligence.adverseActor.features import contexts, features
from intelligence.entityExtraction.contract import EntityExtractionError
from services.mediaPostProcess.mediaEntityExtractionService import MediaEntityExtractionService
from services.mediaPostProcess.mediaMemberPostProcessingService import (
    prepare_members, model_manifest, MediaMemberPostProcessingService)


def entity(name='Alex', start=0):
    return {'entityType':'INDIVIDUAL', 'memberName':name, 'aliases':[],
            'groupingEvidence':[], 'mentions':[{'field':'body','start':start,
            'end':start+len(name),'text':name,'evidenceSentence':'Alex was charged.'}]}


def test_threshold_is_strict_and_never_treated_as_probability():
    classifier = object.__new__(AdverseActorClassifier)
    classifier._threshold = .4
    classifier._model = Mock()
    classifier._model.decision_function.return_value = np.array([.4, .40001, -.8])
    rows = [{'memberName':'Alex','aliases':[], 'entityType':'INDIVIDUAL',
             'contexts':[{'text':'Alex was charged.'}]}] * 3
    assert classifier.predict_rows(rows) == [False, True, False]
    classifier._model.decision_function.return_value = np.array([float('nan')]*3)
    with pytest.raises(EntityExtractionError):
        classifier.predict_rows(rows)


def test_missing_target_or_invalid_span_never_becomes_a_prediction():
    with pytest.raises(ValueError):
        features({'memberName':'Ann', 'entityType':'INDIVIDUAL',
                  'contexts':[{'text':'Joanne was arrested.'}]})
    with pytest.raises(ValueError):
        contexts({'title':'', 'body':'Other was charged.'},entity())


def test_target_features_differ_for_accused_and_authority():
    text='Detective Sara arrested Alex for fraud.'
    def row(name):
        return {'memberName':name,'entityType':'INDIVIDUAL','contexts':[{'text':text}]}
    accused, officer = features(row('Alex')), features(row('Sara'))
    assert 'before_arrested' in accused and 'after_arrested' in officer
    assert accused != officer


def test_service_enriches_each_entity_and_persists_boolean_in_hash_and_json():
    result={'status':'COMPLETED','schemaVersion':'1.0','calculationVersion':'ner-v1',
            'entities':[entity()], 'unresolvedNameLinks':[]}
    ner=Mock(metadata={'calculationVersion':'ner-v1'})
    ner.extract_many.return_value=[copy.deepcopy(result), copy.deepcopy(result)]
    actor=Mock(metadata={'calculationVersion':'actor-v1', 'threshold':.2})
    actor.classify_scores.side_effect=[[.6],[-.2]]
    with MediaEntityExtractionService(extractor=ner,actor_classifier=actor) as service:
        output=service.extract_many(iter([('', 'Alex was charged.'),('', 'Alex was acquitted.')] ))
        assert output[0]['calculationVersion']==service.metadata['calculationVersion']
        assert output[0]['calculationVersion']!='ner-v1'
    first=prepare_members(output[0],title='',body='Alex was charged.')[0]
    second=prepare_members(output[1],title='',body='Alex was acquitted.')[0]
    assert first['payload']['isAdverseActor'] is True
    assert second['payload']['isAdverseActor'] is False
    assert first['hash']!=second['hash']
    assert 'isAdverseActor' not in result['entities'][0]
    ner.close.assert_called_once()


def test_bad_actor_artifact_fails_instead_of_silently_writing_false(tmp_path):
    (tmp_path/'manifest.json').write_text((DEFAULT_MODEL_DIR/'manifest.json').read_text())
    (tmp_path/'model.joblib').write_bytes(b'wrong artifact')
    with pytest.raises(EntityExtractionError,match='Incompatible'):
        AdverseActorClassifier(tmp_path)


def test_packaged_model_is_frozen_and_empty_batch_is_supported():
    classifier=AdverseActorClassifier()
    manifest=json.loads((DEFAULT_MODEL_DIR/'manifest.json').read_text())
    assert manifest['releaseStatus']=='INITIAL_PILOT'
    assert len(manifest['trainingArticleIds'])==80
    assert not (set(manifest['trainingArticleIds']) & set(manifest['checkArticleIds']))
    assert 'trainingArticleIds' not in classifier.metadata
    assert 'checkArticleIds' not in classifier.metadata
    assert classifier.classify(title='',body='',entities=[])==[]
    assert isinstance(classifier.classify(title='',body='Alex was charged.',entities=[entity()])[0],bool)


@pytest.mark.parametrize('invalid',[1,0,None,'true'])
def test_payload_rejects_non_boolean_actor(invalid):
    e=entity();e['isAdverseActor']=invalid
    with pytest.raises(ValueError,match='boolean'):
        prepare_members({'status':'COMPLETED','schemaVersion':'1.0','entities':[e]},title='',body='Alex was charged.')


def test_actor_decision_alone_versions_the_member():
    result={'status':'COMPLETED','schemaVersion':'1.0','entities':[entity()]}
    result['entities'][0]['isAdverseActor']=False
    before=prepare_members(result,title='',body='Alex was charged.')[0]['hash']
    result['entities'][0]['isAdverseActor']=True
    assert before!=prepare_members(result,title='',body='Alex was charged.')[0]['hash']


def test_enrichment_does_not_hide_a_changed_ner_version():
    ner=Mock(metadata={'calculationVersion':'v2'})
    ner.extract.return_value={'calculationVersion':'v1','status':'COMPLETED','entities':[]}
    actor=Mock(metadata={'calculationVersion':'actor-v1'})
    service=MediaEntityExtractionService(extractor=ner,actor_classifier=actor)
    with pytest.raises(EntityExtractionError,match='changed mid-run'):
        service.extract(title='',body='Alex was charged.')
    actor.classify_scores.assert_not_called()


def test_entity_scores_are_saved_in_the_right_member_manifest():
    alex, sara=entity(),entity('Sara',9)
    alex.update(isAdverseActor=True,adverseActorScore=.6)
    sara.update(isAdverseActor=False,adverseActorScore=-.3)
    alex['mentions'][0].update(votes=2,scores={'ner':.95})
    sara['mentions'][0].update(votes=2,scores={'ner':.87})
    metadata={'calculationVersion':'combined-v1',
              'models':{'ner':{'repo':'a/ner','revision':'ner-sha'}},
              'policy':{'threshold':.8,'minimumVotes':2},
              'adverseActor':{'modelVersion':'svm-v1','modelSha256':'svm-sha',
                              'threshold':.2,'labelStatus':'AI_PROPOSED_NOT_HUMAN_VALIDATED'}}
    result={'status':'COMPLETED','schemaVersion':'1.0',
            'calculationVersion':'combined-v1','entities':[alex,sara]}
    extractor=Mock(metadata=metadata)
    extractor.extract_many.return_value=[result]
    service=MediaMemberPostProcessingService(extra_columns=False,extractor_factory=lambda:extractor)
    service._persist=Mock(return_value='INSERTED')
    assert service.extract_and_save_batch([{'snapshot':{
        'vv_media_id':410,'title':'','body':'Alex and Sara','analysis_id':500,
        'analysis_source_version':1},'fingerprint':'input-v1'}])==[(410,'INSERTED',None)]
    _, members, common=service._persist.call_args.args
    assert 'mappingVersion' not in common
    for member, expected_score, ner_score in zip(members,[.6,-.3],[.95,.87]):
        assert 'schemaVersion' not in member['payload']
        assert 'adverseActorScore' not in member['payload']
        manifest=member['processor_manifest']
        assert manifest['adverseActor']['score']==expected_score
        assert manifest['entityExtraction']['mentions'][0]['scores']=={'ner':ner_score}
        assert manifest['entityExtraction']['models']['ner']=={'name':'a/ner','version':'ner-sha'}
        assert manifest['adverseActor']['models']['svm']=={'name':'svm-v1','version':'svm-sha'}
        assert manifest['inputKey']=='input-v1'


@pytest.mark.parametrize('score',[None, float('nan'), -.3])
def test_manifest_rejects_missing_or_inconsistent_actor_scores(score):
    e=entity();e.update(isAdverseActor=True,adverseActorScore=score)
    with pytest.raises(ValueError,match='actor score'):
        model_manifest({'adverseActor':{'threshold':.2}},e)


def test_repository_stores_each_manifest_and_refreshes_changed_processing(monkeypatch):
    from repositories.mediaPostProcess import mediaMemberPostProcessRepository as repo
    monkeypatch.setattr(repo, 'Json', lambda value: value)
    snapshot={'vv_media_id':410,'core_id':9001,'version':1,'deleted':False,'positive':True}
    monkeypatch.setattr(repo,'snapshot',lambda *args,**kwargs:snapshot)
    old=[{'id':1,'media_record_id':9001,'media_version':1,'extracted_member_id':1,
          'member_hash':'h1','processor_manifest':{'inputKey':'old'}}]
    cursor=MagicMock()
    cursor.fetchall.return_value=old
    cursor.fetchone.side_effect=[{'coalesce':1},{'at':'boundary'}]
    cursor.rowcount=1
    connection=MagicMock()
    connection.cursor.return_value.__enter__.return_value=cursor
    member={'hash':'h1','payload':{'memberName':'Alex'},
            'processor_manifest':{'inputKey':'new','adverseActor':{'score':.6}}}
    assert repo.save_members(connection,snapshot,[member],{'inputKey':'new'})=='REPLACED'
    insert=next(call for call in cursor.execute.call_args_list if 'INSERT INTO' in call.args[0])
    assert insert.args[1][4]=={'memberName':'Alex'}
    assert insert.args[1][5]==member['processor_manifest']
