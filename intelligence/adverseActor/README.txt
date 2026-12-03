Initial CPU adverse-actor classifier (precision-v1)

MediaEntityExtractionService adds isAdverseActor (JSON boolean) to every extracted
person/organization. The existing media-member job persists this field in
member_payload; no DB migration is required. It runs only for adverse articles.

True: the model flags the target as implicated in alleged wrongdoing according
to the article. This is not a finding of legal guilt. False: not flagged by the
conservative model; it does not establish innocence or the absence of risk.

The trusted local model.joblib and manifest.json must ship together. Use the
versions in requirements.txt (Python 3.11); no new dependencies or GPU are needed.
One SVM is loaded per service, not per article. Artifact/runtime mismatch and
invalid contexts fail explicitly rather than writing fabricated false values.
The SVM margin is not a probability. Do not replace the threshold with 0.8 as
though it meant 80% confidence.

Model trained on 80 articles; threshold selected using 3 article-grouped inner
folds on those 80 articles only. The remaining 20 articles check the frozen
model. No refit on all 100 articles after checking. See the model manifest for
the exact split, threshold, checksums and AI_PROPOSED label status.

Initial internal results: final single model 56 TP / 2 FP / 161 TN / 23 FN on
20 check articles (precision 96.55%, recall 70.89%). Nested 5-fold evaluation of
the selection procedure across 100 articles: 188 TP / 11 FP / 724 TN / 211 FN
(precision 94.47%, recall 47.12%). The five outer models differ. The weakest
outer fold has precision 75.76%; precision is not guaranteed on new sources.
The corpus was already used in earlier experiments and labels were proposed by
AI, not independently human verified. These scores use reference entities,
not an end-to-end NER accuracy evaluation. A fresh human-reviewed set is needed
before relying on these figures as production quality guarantees.

Existing command: python -m jobs.mediaMemberPostProcessingJob --mode initial
For existing members: use the existing --mode reprocess --vv-media-id ID options
to select records. This implementation has not run a database production job.
The combined NER/actor calculation fingerprint invalidates previous results;
actor decisions participate in semantic member hashes and history versioning.

Persisted member_payload contains the entity, mentions and isAdverseActor, with
no repeated schemaVersion. The extraction API still validates its internal
schema. processor_manifest contains parallel entityExtraction and adverseActor
sections: models are identified by name/version, alongside thresholds and
per-entity scores. NER scores are linked by mention field/start/end; SVM score
is a decision_margin. Training details stay in the packaged model manifest.
The mapping version is internal to the input fingerprint, not a stored field.
Reprocessing with a different input fingerprint also refreshes provenance when
semantic results are unchanged. No database production run has been performed.

Training scripts, predictions and research results live outside the project:
C:/Users/Hajibashi.Saba/Desktop/research/entity-extraction-cpu/
adverse-actor-benchmark-100/precision-production-v1/
