# Audit response and follow-up selection research

## Decision

Both exploratory trials were rejected on 2026-12-04. The working summarizer is restored byte-for-byte to V5.2.4, SHA-256 `64c5b01f686883e69f8469e912baaea9f39d58198aee6ea0e459e70b91da9195`. There is no retained V5.2.5 implementation.

The user assigned GMA's Other Stories removal to the acquisition owner. Treat that cleanup as an upstream dependency and exclude it from summary development. Existing acquisition changes already present in the branch were left intact. No deployed fix was verified in this experiment, and the original supplied GMA bodies were not replaced.

The product target remains a useful, acceptable overview within local resource limits. A missing secondary number or minor editorial roughness is not by itself grounds for rejection. The difficulty here is selecting a finding and its material response together, rather than trading away their relationship.

## Where the gap belongs

The supplied PCIJ article 33 already contains Comelec's acceptance of audit recommendations, later CAF-request practice, reportedly undertaken warehouse repairs, and later warehouse-agreement signing/renewal information. These are narrative content, not website widgets. The gap belongs in sentence selection and context handling.

V5.2.4's qualification recognizer mainly handles dismissal recommendations and selected exculpatory wording. Its normal ranking also penalizes many statements using `said`. Consequently, an explicit administrative response and later follow-up can lose to legal boilerplate or an earlier contract description.

Only four of the 91 known articles mention an audit. PCIJ is the sole observed positive example with explicitly reported later follow-ups. Other audit mentions concern a court's account of an audit, an institutional affiliation, and accounting rules. These do not support claiming a general audit-response abstraction has been established.

## Exploratory design and outcome

The trials reused the current word vectors, sentence features, priority-slot selection and existing output checks. There was no new function, external model, source-specific branch or ingestion mechanism. Recognition was restricted to audit-bearing bodies and explicit agreement/disagreement with audit recommendations or findings, plus a subsequent/succeeding/follow-up audit/report mentioning specified changed practice or reported remedial action. They did not cover general denials or infer that a promise to comply was completed compliance.

| Variant | Mechanism | PCIJ adaptive result |
| --- | --- | --- |
| V5.2.4 baseline | Existing selection | Explicit COA 60-contract/PhP2.58-billion CAF finding; legal excerpts, warehouse damage and old lease detail; material response and follow-up omitted. |
| Rejected trial A | Reserve response/follow-up slots and increase their ranking scores | Gains management acceptance, later CAF requests, reportedly undertaken repairs and later MOA signing/transmission. Drops the explicit main audit-finding sentence and warehouse damage finding. |
| Rejected trial B | Remove score boosts and prefer title similarity for the reserved follow-up | Gains management acceptance and warehouse repairs; still misses the CAF follow-up and keeps old MOA detail without the later update. Also drops the explicit main audit-finding sentence. |

Both adaptive trials retain a PhP2.58-billion sentence saying that contracts without the required CAF should be deemed null and void. They do **not** lose all mention of the central monetary issue. However, that sentence starts `In addition`, leaves CAF unexplained after dropping its defining sentence, and gives the legal consequence in place of the explicit attributed finding. Trial A also introduces repair/update sentences without preserving their specific underlying findings. Trial B fails to capture the principal later compliance update that motivated the experiment.

Losing the number 60 alone would be an acceptable secondary omission. The rejection rests on incomplete relationships and unstable choice of relevant follow-up, not a requirement to retain every detail. Trial A offers a real partial gain but does not establish a sufficiently dependable overall improvement to retain its new rules. Fixed-three-sentence outputs compress the relationships further. Both trials still route PCIJ as `AUTO_CANDIDATE`, illustrating that structural flags do not certify meaningful coverage.

The title-similarity trial also shows why lexical similarity is insufficient: an update repeating audit-authority language can outrank the update about the title's actual issue, particularly when the issue is expressed through different terms or an abbreviation. More response regexes or a stronger score would not resolve that relationship reliably.

## Evidence and limits

Artifacts are in `data/reports/summary-audit-response-2026-12-04/` (ignored research output): frozen baseline, two rejected modules, all 91 unchanged known inputs, plan, 546 full results, 546 structural audits, changed outputs, manifest, and `review.html`. The HTML presents PCIJ before/after candidates and the full supplied article.

Each of three variants ran on 91 articles with adaptive and fixed-three-sentence settings. All 546 results pass body fingerprint, exact selected spans, ordered unique indices, joined text, absolute/adaptive/fixed caps and nonempty candidate checks. For each trial and setting, only PCIJ's text/status/flag tuple changes; the other 90 remain unchanged. This establishes narrow observed impact, not broad semantic accuracy. The unchanged articles were not all newly re-reviewed for meaning in this experiment.

These are development comparisons on previously reviewed evidence, not fresh validation. No unit/integration tests were added, changed or run. No model inference, Excel write, acquisition-code change, database operation, stored-record reprocessing, commit, push or deployment occurred. Workbook and original query-3 hashes were checked unchanged. Existing manual-review candidate-text retention remains in place.

## Next evidence step

Use [the targeted development query](media-summary-audit-response-development-2026-12-04.sql) to obtain several genuinely different audit-response layouts before designing another change. It reuses the established read-only server-export pattern:

- Discover source names through `common.lkup_media_source`, inspecting the newest 100 current, nondeleted records per source.
- Exclude all 91 known title/body fingerprints plus historical exclusions.
- Select at most four later-report cue articles, four response cue articles, and two audit-reference controls, with at most two rows per source per cohort.
- Treat cue words as discovery hints. A response may be unrelated to an allegation, and a later report may describe a promise, partial correction or uncertain action.
- Return fewer rows or zero rows honestly. This bounded pool may miss older relevant stories; do not silently widen it or claim there are no relevant stories in the database.

The query is prepared but has not been executed against PostgreSQL here. It returns a result grid, not an automatically saved local file. Export UTF-8 CSV with headers and complete bodies. This batch is development evidence, not an acceptance holdout. Multiple records may still describe the same underlying story despite exact fingerprint exclusions; screen that on receipt.

Before another implementation, identify the main finding and material response independently in each source, distinguish intended action from reported completed action, and inspect whether the existing context mechanism can retain their relationship within the budget. A later rule should be justified across several positive and negative examples rather than tuned solely to PCIJ. A writing model remains premature while the selection itself is unstable.

GPT-6.1 Sol at medium effort remains a suitable recommendation for this scoped supplied-source review and design. No model or effort setting was changed.
