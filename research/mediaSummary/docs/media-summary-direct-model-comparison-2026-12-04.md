# Direct model writing versus frozen V5.2.7

Subsequent research direction and results: [query-6 intake and a genuinely different Phi-4-mini model](media-summary-fresh-query6-and-phi4-comparison-2026-12-04.md). That experiment supersedes the next-work suggestion below: V5.2.7 remains a fallback, and fresh generation is conditional on a useful candidate rather than automatically returning to baseline-only evaluation.

## Question and scope

The user approved changing research direction: stop adding rules to familiar sentence-selection failures and compare a genuinely different method. V5.2.7 is frozen, not replaced. This package asks whether the installed Qwen 3.5 4B model can write a more useful limited overview directly from the complete article at an acceptable local resource cost.

The baseline copies ranked source sentences and adds explicitly recognized context. The alternative reads the same complete prepared article and writes new prose. That is a change from extractive summarization, which selects original wording, to abstractive summarization, which generates wording. It can connect distant facts more naturally, but can also invent or distort facts. Fluency is not acceptance.

This is a one-off experiment, not production integration or a reusable review service. No summary implementation, source-acquisition rule, spreadsheet, database record, dependency or model weight is changed. No unit/integration tests, training, commit or deployment are part of it.

## Fixed inputs and generation design

The pre-generation plan and baseline are under `data/reports/summary-direct-model-comparison-2026-12-04/`. The baseline source SHA-256 is `48bf2c8264768e9118577c9ba49ac33bf4ecbcfd0aebd89bd9a5e57d61d5913f`, version 5.2.7. Research outputs are ignored by Git and need separate preservation when moving machines.

Eight known development articles are fixed before generation, in order: GMA 179124 and DOJ 633 as straightforward previously accepted controls; OneNews 222430 for allegation/current status; PCIJ 33 for audit/response; court 211420 for earlier/final outcome; PCIJ 32 for finding/official position; Interaksyon 309191 for the explanation of tribunal authority; SEC 31076 for registration, authorization and protective advice. Inputs range from 174 to 2,457 words. This is deliberately informative development evidence, not an unseen or representative acceptance sample.

Each approach receives the same unchanged prepared body and title. The direct writer does not receive V5-selected sentences, prior reviewer findings, article-specific instructions or new source cleanup. Previous source transformations and assumed acquisition fixes remain recorded in the existing corpus; this experiment does not verify their deployment.

Use the installed `qwen3.5:4b` model, digest `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`. Settings preserve temperature 0, seed 42, thinking disabled, four threads and an 8,192-token context allowance. A token is the model's unit of text processing. The direct writer receives a 768-token output allowance, rather than the earlier evidence-selector's 400-token allowance, because it now has to produce prose. Aim for 120–220 words, fewer for short articles and at most 300 for complex ones. Record actual lengths; do not truncate the baseline to make the lengths match.

One generic prompt asks for the main actors, attributed event, latest material outcome, relevant reply/update/exception and correctly connected amounts. Secondary detail, statutory boilerplate and repetition may be omitted. No per-article prompt tuning is allowed in this batch. The complete generic prompt, exact requests and raw responses are preserved.

Requests are serial, meaning one at a time. The initial unloaded-model memory guard is 4.5 GiB available physical memory; subsequent requests require at least 1 GiB while loaded. Before/after snapshots do not measure peak usage or prove comfortable concurrent use. The model is unloaded at completion or failure. Two initial attempts stopped just below the preset guard before any inference; their environment records are preserved separately.

Record generation stop reasons, word limits, model-reported input/output token counts and elapsed time. Possible context pressure or output truncation stops the batch without silently clipping the article or changing the prompt. No independent tokenizer audit is provided, and this short/medium input batch does not establish support for documents exceeding the context allowance.

## Review and decision policy

Use the previously approved GPT-6.2 Sol reviewer at high effort for paired source/candidate assessment, with method labels hidden. The reviewer has prior knowledge of several articles and baseline outputs: this is contextual development review, not independent or fully blind evaluation. Preserve candidate-level judgments and exact evidence; do not rewrite previous raw labels.

An acceptable candidate is a useful limited overview preserving central purpose, attribution, material outcome and relevant qualifications. Minor awkwardness and secondary omissions are allowed. Borderline is a useful overview with a stated scope limit and no materially misleading overall account. A correction case confuses a central relationship, status, ownership, negation, material reply or chronology, or introduces consequential unsupported information.

Advance only if there are meaningful improvements on difficult cases without material regressions on the accepted controls. Report quality, length, time and memory separately. No routing status, quotation-membership check or fluent wording can substitute for the meaning assessment.

If direct writing exposes material failures, the authorized next comparison is one generic structured-evidence-then-writing variant on at most three failed cases. That variant would first record attributed facts and supporting quotations, then compose a summary from that evidence. It introduces another possible omission point and more runtime, so it is conditional, not the default architecture. Do not tune a separate prompt for each article or resume baseline rule patches. A staged approach evaluated on selected known failures remains development evidence.

## Fresh sample and user action

All four supplied query CSVs and all local summary article collections were checked against the current 97 known article IDs. None supplies unused articles. The new read-only PostgreSQL query is `docs/media-summary-architecture-fresh-sample-2026-12-04.sql`.

It reads source names dynamically from `common.lkup_media_source`, examines the newest 100 current/nondeleted records by internal ID per source, excludes all 97 known IDs and historical/current normalized title/body fingerprints, deduplicates normalized bodies, and selects up to two cases in each of four cohorts: court outcome, audit response, allegation response and general control. Each cohort uses at most one article per source. Cohorts are discovery cues, not verified labels; few or zero results are valid. The SQL has been inspected locally but not executed against the server in this session.

Run the whole SELECT and export the result grid as UTF-8 CSV with headers and complete body text **after local inference has finished and the model has been unloaded**. The user explicitly requested serial work because of RAM limits. Successful execution does not save a local file automatically. Do not replace inconvenient results or silently fix article content after viewing model outcomes. Retain long articles intact and assess context feasibility explicitly before generating. The fresh sample remains separate from this known-case comparison and is required before claiming that any improvement generalizes.

## Results

### Direct writing: completed

All eight requests completed with nonempty outputs, normal stop reasons, at most 300 words and no reported context pressure. Generation took 817.2 seconds (13.6 minutes), with individual requests taking 44.8–174.1 seconds. Outputs were 149–255 words. The largest reported input was 3,819 tokens; these results do not establish support for documents beyond the 8,192-token context allowance. The model was unloaded after the batch, leaving approximately 7.3 GiB available in that snapshot. These are elapsed times and memory snapshots, not throughput or peak-memory guarantees.

The paired GPT review produced the following judgments. These are eight deliberately selected known development cases, so the counts are not an estimated success rate on future articles.

| Article | Challenge | V5.2.7 | Direct writing |
| --- | --- | --- | --- |
| GMA 179124 | Diplomatic event control | Acceptable | Acceptable |
| DOJ 633 | Ranking announcement control | Acceptable | Acceptable |
| OneNews 222430 | Allegation, response and new probe | Needs correction | Needs correction |
| PCIJ 33 | Audit findings and later response | Needs correction | Needs correction |
| Supreme Court 211420 | Earlier calculation versus final ruling | Needs correction | Needs correction |
| PCIJ 32 | Election findings and official position | Needs correction | Needs correction |
| Interaksyon 309191 | Tribunal authority and disputed threshold | Needs correction | Acceptable |
| SEC 31076 | Investment warning and authorization | Acceptable | Needs correction |

Each method has three acceptable candidates and five requiring correction. The direct writer recovers important omitted context, including the tribunal's authority and the Supreme Court's illegal-dismissal finding. It also introduces consequential unsupported connections: reversing who questioned whose timing, attaching an earlier deduction to the final court calculation, overstating a later contract's effect, and misattributing a defense to the wrong official. On the SEC control it overstates the regulator's conclusion and gives incomplete penalty conditions. This fails the predeclared requirement for improvement without material control regressions. **Do not replace V5.2.7 with direct Qwen writing or deploy it automatically.**

The reviewer used GPT-6.2 Sol at high effort, with method labels hidden. Its raw judgments are preserved in `gpt-review-part1.json` and `gpt-review-part2.json`; the joined method identities are in `comparative-results.json`. A separate local integrity check verified all 88 cited source/candidate quotations as exact substrings. That check validates references, not semantic correctness. The reviewer previously knew several cases, so this remains contextual GPT assessment, not independent human labeling.

Open `data/reports/summary-direct-model-comparison-2026-12-04/review.html` to read both complete candidate texts alongside their source and detailed judgments. Manual-review baseline candidates retain their text and display their routing tag; the GPT judgment is shown separately. Research-generated candidates are marked `RESEARCH_ONLY`.

### Bounded two-stage follow-up

The conditional follow-up uses two known correction cases: OneNews 222430 for actor/allegation relationships and Supreme Court 211420 for earlier/final outcome distinctions. It does not cover the audit case or establish control retention. The single generic evidence prompt records at most ten attributed facts, each with a contiguous quotation, then the writer receives those facts and quotations. The writer does not receive the full article a second time. Exact quote/schema checks gate writing, but cannot certify that the recorded statement accurately interprets its quote.

The same model, seed, temperature, context and thread count apply. Evidence generation allows 1,536 output tokens and writing 768. This adds a second inference and another omission point; its quality must justify that cost. The plan and runner are recorded under `staged/plan.json` and `run-staged.py`. One attempt per stage, no article-specific prompt changes or repair retries.

Both evidence requests completed, but neither passed the gate, so **no writing requests were made and no two-stage summaries were produced**:

| Article | Evidence request | Result |
| --- | --- | --- |
| OneNews 222430 | 162.5 seconds, 823 output tokens, normal stop | All ten facts omit the required `status` field; none of the quotation strings is an exact source substring as emitted. Writing skipped. |
| Supreme Court 211420 | 379.1 seconds, 1,536 output tokens | Reaches the output ceiling while emitting the evidence list; response is truncated. Writing skipped. |

The first failure needs qualification. Removing the model's extra outer quotation marks makes five quotations exact; additionally normalizing typographic quotation marks and apostrophes makes eight match. The remaining two quotations still change or omit source wording. These diagnostic checks are saved separately and did not repair the evidence or change the acceptance gate. The missing field is a contract failure, not proof that all facts are substantively wrong. The runner requested JSON mode with an example schema in the prompt; it did **not** enforce a decoder-level JSON schema. Such enforcement could address missing fields, but would not itself guarantee correct attribution, exact quotations or coverage. The court failure is an output-length limit, not evidence that the full article exceeded the input context.

The follow-up consumed another 541.6 seconds (9.0 minutes) without an eligible writing-stage input. Total recorded model-request time across direct and staged experiments is 1,358.8 seconds (22.6 minutes), excluding GPT review and preparation. The final unload response reports `unload`, the loaded-model list is empty, and the final available-memory snapshot is 7.36 GiB. No further local requests are queued. V5.2.7 and the Excel workbook hashes remain unchanged from the start of this objective.

### Decision and next work

Keep V5.2.7 frozen as the cheap candidate generator, with manual-review text retained. Neither the direct writer nor this particular two-stage setup is ready for automatic replacement. The follow-up did not reach semantic summary assessment, so it cannot establish that two-stage summarization generally fails. No additional prompts, output-budget increases or baseline heuristics are being tried in this batch.

The user can now run the fresh-sample SQL and export its grid. First assess acquisition completeness and context feasibility on those untouched results, then evaluate the frozen baseline against the source with the approved GPT reviewer. This supplies new evidence about practical acceptability without another local Qwen load. Keep source-acquisition problems for their owners; do not hide them by silently repairing selected articles after seeing results.

If the new cases still show unacceptable central errors, the next architecture decision should explicitly compare a more capable writer or a bounded evidence representation against the measured extra cost. A schema-constrained evidence list or source sentence identifiers are possible future designs, not validated solutions or approved new production components. Do not equate this one small-model experiment with rejection of all generative models, and do not claim readiness from improved prose alone.

The complete review page, raw requests/responses, frozen inputs, GPT labels, identity checks, 88 exact reviewer quotation checks, generation checks and file manifest live in `data/reports/summary-direct-model-comparison-2026-12-04/`. That directory is ignored by Git and requires separate preservation when moving machines. No training, unit/integration test execution, deployment, database writes or commits occurred during this comparison.
