# V5.2.10 narrow warning fix: reviewed-set comparison

## Change

Generic concluding transitions now require either a recognized ruling action or a local decision/order subject before they trigger an unrecognized-ruling warning. A later citation to a Supreme Court decision does not alone establish this local subject. Explicit WHEREFORE openings and recognized closing markers retain their safeguards. Partial grants, modified decisions and the narrow SO ORDERD spelling variant remain supported. This is bounded textual recognition, not general legal reasoning or a source-name exception.

## Verification

- 48 relevant tests passed in vv-env: summarizer, summary handler and post-processing service. New cases cover ordinary advisory transitions, generic transitions with local decision subjects, and standalone closing markers.
- Reran both V5.2.8 (staged baseline source) and V5.2.10 on the same 105 cleaned input/title pairs from the previous comparison, using hybrid/adaptive selection and maxInputChars=140000. Reproduced every V5.2.8 baseline summary, status and flag list.
- 104 articles match V5.2.8 in summary text, status and flags.
- Supreme Court 211348 retains the complete final ruling deleting back wages and preserving separation pay. Compared with V5.2.8, that sentence replaces the earlier award sentence. Status remains MANUAL_REVIEW with RULING_CLOSURE_SPELLING_VARIANT. Its summary/status/flags are unchanged from V5.2.9.
- SEC_PH 1100 and 31685 have unchanged summary text and return to their V5.2.8 routing: AUTO_CANDIDATE, no flags. Both V5.2.9 false alarms are removed.
- No summary text changed from V5.2.9 on any of the 105 cases. All selected sentences match their cleaned-source positions.

## Interpretation

No newly degraded summary text was observed in this previously seen reviewed set. This is regression evidence, not unseen evaluation or general factual approval. Existing defects in unchanged summaries remain. AUTO_CANDIDATE still means structural checks passed, not verified meaning. Long-input candidates remain manual-review drafts.

comparison.html shows complete before/after candidates for the three relevant cases. results.json preserves all 105 full results, prior V5.2.9 outputs, input locations/fingerprints, settings, and implementation fingerprints. No database writes, commits, or changes to the staging selection were made. The new fix and tests remain working-tree changes on top of previously staged V5.2.8 work.
