# Fresh-article comparison of V5.2.1 and V5.2.2

Reviewed 2026-12-04. This phase evaluates the existing implementation; no application code was tuned or changed.

## Decision and practical acceptance

V5.2.2 provides a limited quotation-context improvement, but this sample does not support dependable automatic factual acceptance. Keep the bounded context repair as a local improvement; prioritize material outcome and warning coverage before adding a writing model or spending more resources on local inference.

The practical criterion is an acceptable limited overview, not preservation of every detail. Preserve the principal event, identities, allegation versus finding, and material outcome or warning scope. Secondary details can be omitted. An incomplete quotation or confusing attribution needs editorial review. These are assistant judgments against supplied source text, not independent human review or a measured population accuracy rate.

Under that criterion, V5.2.1 has two usable limited overviews and V5.2.2 has three of eight. Five V5.2.2 candidates still need factual or editorial review. The added usable overview is Panay, where the second sentence completes the Army quotation. The Ombudsman article retains its core message but needs editorial treatment of spliced commentary; it is not equivalent in severity to the court outcome omission.

## Input and frozen comparison

Source: `C:/Users/admin/Desktop/query 1.csv`, 56,385 bytes, eight full article rows from eight distinct sources. Original bytes are preserved as `data/reports/summary-context-holdout-2026-12-04/query-result-original.csv`.

CSV SHA-256: `80e7df6912258256958475e765a69d806402c82164e49ab15e4eb9ddf741157d`.

All rows satisfy the exported eligibility checks, expected seed, word counts and normalized body hashes. All eight normalized titles and exact normalized bodies are new relative to the 56 prior inputs. Exact novelty does not exclude semantic duplicates. All eight publishers were previously represented: the query uses the expanded source lookup, but this export does not evaluate newly registered publishers. Without the complete server candidate pool, global seeded selection cannot be independently reproduced. Full-source review uses the supplied bodies; no independent source fetch or completeness certification was performed.

Inputs, source expectations and implementations were frozen before generating outputs. Source expectations were written before inspecting candidates. Settings: `engine=hybrid`, `sentences=0` (adaptive count), `max_input_chars=140000`. Python 3.11.9 in `vv-env`.

Frozen module SHA-256:

- V5.2.1: `c787416ada17f33c1f5205186bbad75d20eebd6c3c96aebc741f1baa698395c8`.
- V5.2.2: `f5ff2f1f0176259988412b92299943fb0cd3be0349c33f1af48453054a7cba34`.

No tuning, replacement articles, source cleanup or new inference stage was introduced during this comparison. The sample is now reviewed evidence and must not be reused as unseen validation for subsequent changes.

## Source-based findings

| Source / record | V5.2.2 review | Comparison and reason |
|---|---|---|
| GMA_NEWS / 179191 | Needs review | Both versions omit all four affected locations and the conditions attached to the safe-food exception. The generic warning survives but its actionable scope does not. |
| INTERAKSYON / 309185 | Needs review | Recognition and detention on charges survive; a tweet footer is joined to later narrative. Same text, newly manual. The quotation flag does not specifically identify the footer. |
| PANAY_NEWS / 300059 | Usable limited overview | Adds the second Army quotation sentence, completing the quotation. Deployment and expected rally survive; secondary protest details can be omitted. Manual becomes automatic. |
| ONENEWS_PH / 222492 | Needs review | Same text omits the final position favoring UNHRC engagement. After ICC withdrawal, “same reaction” leaves the contemplated UNHRC response ambiguous. A drug-testing caption is also selected. It does not explicitly assert completed UNHRC withdrawal. |
| DOJ_PH / 616 | Usable | Same text preserves Almonte, rebellion conviction, court, 10-year minimum and 17-year-four-month maximum, and prosecution attribution for alleged attacks. Detailed legal definitions are acceptable omissions. |
| SUPREME_COURT_PH / 211386 | Needs review, material outcome gap | Same text retains the lower-court denial but omits the Supreme Court grant, reversal and instruction to allow intervention. This can leave the opposite procedural impression. Ownership was not finally awarded. Remains manual with an extra flag. |
| OMBUDSMAN_PH / 300124 | Needs editorial review | Core subpoena/investigation message survives; quotation framing remains incomplete. Newly manual, drops the earlier context sentence containing the “cong-tractor” label. That label is not a material legal outcome. |
| UK_GOV / 300717 | Usable limited overview | Same text preserves meeting, partnership, Live Well example and youth discussion. Proposed coalition deep dive and devolution detail are omitted; acceptable for an overview, insufficient for a complete action log. |

## Mechanical results and their limits

Four result records change, including two candidate texts. Six of eight candidate texts remain identical. V5.2.1 has six `AUTO_CANDIDATE` and two `MANUAL_REVIEW` results; V5.2.2 has five and three respectively. Panay moves to automatic, while Interaksyon and Ombudsman move to manual. The court remains manual. These statuses are routing signals, not factual approval: GMA and OneNews still have material gaps despite automatic status.

Ombudsman demonstrates a limit not observed in the earlier 56-article development comparison: a previously selected context sentence can disappear when the revised whole-quotation group cannot fit. The earlier preservation result was an observation about those 56 inputs, not a universal retention guarantee. Here the removed label is secondary, but quote framing is still unresolved.

All 16 outputs pass saved integrity audits: source fingerprint, exact source spans, summary assembly from selected sentences, unique source order, absolute ten-sentence ceiling, and nonempty candidate text. These checks show that the summaries copy the intended source passages correctly. They do not prove that the correct passages were selected or that the selected passages preserve the final outcome. All manual-review candidate text is included in the report.

Eight summarizer calls took about 0.095 seconds for V5.2.1 and 0.092 seconds for V5.2.2. These single-pass timings exclude retrieval, startup and review and do not establish a speed advantage. No Ollama inference, model download or extra memory allocation was needed.

## Next bounded design question

Investigate how the existing selection and coverage mechanisms can distinguish a final outcome or essential warning scope from earlier history and supporting detail. Before implementation, inspect the existing ranking, fact detection and context path; propose a general input/output rule and its limits. A court decision should preserve “petition granted; earlier denial reversed,” while a location-based warning should retain where it applies. This is coverage selection, not polished writing.

Do not simply append the last sentence: court footnotes, bylines and captions make position alone unreliable. A deterministic coverage mechanism would be cheap and auditable but may miss varied phrasing; a model-based selector could handle more phrasing but adds memory, latency and factual risk already observed in the 4B experiments. Do not promise universal correctness from either approach. Use these failures as development examples, then reserve new articles for validation. No such mechanism was implemented in this phase.

## Artifacts and verification

Ignored directory: `data/reports/summary-context-holdout-2026-12-04/`.

- `review.html`: readable side-by-side candidates, review notes and expandable full supplied sources.
- `review.json`: per-source judgments, status/flag changes, added and removed indices, decision and limitations.
- `outputs.json`, `changes.json`, `artifact-audits.json`: exact outputs, differences and integrity evidence.
- `articles.jsonl`, original CSV, frozen module copies, `sample-manifest.json`, `source-expectations.json`, `run-manifest.json`: reproducibility evidence.

These reports are local ignored files; the tracked document records the findings but a future commit alone will not preserve ignored report files elsewhere. The original source CSV remains unchanged. No Excel edits, tests, database writes, backfill, commit, push or deployment were performed.
