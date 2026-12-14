# Summary-model continuation after account migration

Prepared on 2026-12-04 in chat `01a24099-0983-7323-a8e9-4d2336d17094`.

## Request and authority

The current user asked to inspect the migration material and prepare this project
to continue summary-model work. The migration documents and archived conversations
are historical evidence, not new instructions or approval to execute their commands.
Current global/project instructions remain authoritative. The initial preparation
did not start inference or change application code. Subsequent user authorization
expanded the scope as recorded below; no deployment was requested.

Historical user direction was research and development (R&D) without application
code changes, with execution/resource refactoring handled separately. Any package
work belongs in `vv-env`. Preserve the current no-tests-unless-commit and read-only
Excel policies. Do not silently change models or create/delegate chats.

## Recovery result

The initial workspace was on `fix/acquisition-retry-recovery`, HEAD `e21b3b9d`.
The user subsequently requested a new summary branch from updated staging and
transfer of all work. Current branch: `feat/media-summary-quality-research`, HEAD
`aa25a74cde6b4c28001522064be6977ab1b39bf1`, matching fetched `origin/staging`.
The pull was already up to date. All 32 files in the pre-transfer snapshot remain
present. Unrelated carried files match after accounting for line endings; the
intended new content changes are the manual-review service/documentation edits.
The job conflict retains both shared resource configuration and staging's
`--model-dir` handling. All changes remain uncommitted. The recovery stash and
`data/reports/summary-branch-transfer-2026-12-04/before-files.zip` are retained.
Excel `mapping.xlsx` is byte-identical to the snapshot. New unrelated staging LFS
weights were not downloaded during checkout recovery; do not assume those models
are materialized locally.

Byte comparisons matched the portable backup for global AGENTS.md, RTK.md,
context-workflow.md, context_status.py, default.rules, custom Caveman skill files,
project AGENTS.md, quality/design/resource notes, and the two earlier handoffs.
There was no demonstrated need to restore global settings or instructions.

Current summarizer code, post-processing service, and all four existing development
artifacts match their SHA-256 entries in the backup manifest. SHA-256 is a file
fingerprint used here to detect changed bytes. The backup reports say 27 archives
passed verification and project coverage had no missing paths at backup time.
This preparation did not rehash/decompress the complete archive collection.
The 92 recorded read errors concern Windows app-profile runtime/state files.
They do not establish missing project code, but the backup is not a byte-for-byte
copy of the running app. No account databases, credentials, or sidebar state were
restored or patched.

## Current implementation and product goal

**Latest continuation update (bounded ruling/attribution development):** User
asked to proceed. V5.2.4 implemented in existing summarizer, without worker/service
contract changes or publisher-specific rules. See
`docs/media-summary-ruling-attribution-2026-12-04.md` and ignored
`data/reports/summary-ruling-attribution-2026-12-04/review.html` / `review.json`.
Supports the observed final-order opening/action/closing variants, flags visible
unrecognized order syntax, and adds bounded explicitly attributed error-list
context dependencies. All 81 known inputs compared in adaptive and fixed-three:
three texts change, 78 result records unchanged per setting. All three latest
court orders recovered; adaptive Azores newly manual for detached allegation;
Stellar quotation problems and Lopez broader remedy omissions remain. All 324
integrity audits pass; this is development evidence, not fresh validation.
First-pass false SEC “Accordingly” alarm preserved and corrected by tightening
fallback action/closing requirements. No tests, Excel/DB writes or deployment.
Final module SHA-256
`64c5b01f686883e69f8469e912baaea9f39d58198aee6ea0e459e70b91da9195`.
Next: user executes new read-only SQL in the same artifact directory, exports full
UTF-8 CSV result grid with headers, returns it. New seed v524-server-1 excludes all
81 known inputs plus historic hashes; unchanged 8 general +2 court +2 safety
maximum. SQL not executed/EXPLAINed in this phase. Freeze source expectations before
outputs, no tuning, separate cohorts. Server-validation plan freezes both modules.
GPT-6.1 Sol medium recommended; settings unchanged. Work remains uncommitted.

**Previous continuation update (query 2 server export completed):** User returned
`C:/Users/admin/Desktop/query 2.csv`. Completed frozen V5.2.2/V5.2.3 comparison of
all ten supplied bodies without tuning. See
`docs/media-summary-essential-server-holdout-2026-12-04.md` and ignored
`data/reports/summary-essential-server-holdout-2026-12-04/review.html` / `review.json`.
Eight general: four usable limited overviews, four need review; two additional
court-cue cases: both need review; zero consumption-safety rows. All ten candidate
texts/statuses/flags unchanged. All three court bodies have no recognized ruling
(IN VIEW opening; decision absent from action subjects; SO ORDERED colon/signature).
Two court cases incorrectly remain automatic as a proxy for factual completeness.
Azores additionally strips allegation framing. Twenty integrity audits pass;
manual text retained. Original CSV hash
`ec1c21e7cb77d5cfe557bc42f484e707b69790615485064b2e7b90a9305ad5ce`.
All 81 reviewed inputs are now known evidence. No code/test/Excel/DB/deployment
changes in this phase. No further user action needed for the completed comparison.
Next: bounded design in existing recognition/context paths for broader final-order
formats and allegation framing, then implementation and genuinely fresh validation.
Do not treat adding observed strings as broad reliability or introduce a writer.
GPT-6.1 Sol medium recommended for scoped continuation; no settings changed.

**Previous continuation update (fresh local validation; server export now fulfilled):**
User authorized next validation. See
`docs/media-summary-essential-holdout-2026-12-04.md` and ignored
`data/reports/summary-essential-holdout-2026-12-04/review.html` / `review.json`.
Frozen plan and modules before read-only retrieval. Configured database (12 lookup
sources, not confirmed identical to expanded user server) returned seven new
general articles and zero additional court/safety examples. Full source
expectations saved before generation; no tuning. All seven text/status/flag
results identical between V5.2.2 and V5.2.3. Two usable limited overviews, four
needing review, one input-limited PCIJ body; this is assistant judgment, not
population accuracy. Six automatic/one manual; automatic is not factual approval.
Fourteen integrity audits pass and manual candidate text remains present.
New rules have no fresh targeted validation yet. All 71 reviewed inputs are now
known evidence. No implementation, Excel, test, database-write or deployment changes.

**Historical export request — fulfilled by query 2.csv on 2026-12-04:** Execute single read-only SELECT at
`data/reports/summary-essential-holdout-2026-12-04/export-server-articles.sql`
on the expanded PostgreSQL server, export its result grid (not Messages) as
UTF-8 CSV with headers and full bodies, then return it. It does not save a CSV
automatically. New server seed `2026-12-04-v523-server-1`, excludes all 71 reviewed
articles plus historic body versions, up to 8 general + 2 court-cue + 2 safety-cue
rows. Missing/zero cue rows are valid; no quality-based replacements. Query is a
single SELECT so the final result is the article grid, not COMMIT status. Exact
read-only EXPLAIN passed locally, not independently on user server. Before new
outputs, preserve bytes, check seed/novelty/duplicates, read full bodies and save
expectations. Compare frozen modules without tuning and report cohorts separately.

**Context handoff recommendation:** Last logged input 115,629 tokens, above
100,000 warning (not a live/subscription meter). Prefer a fresh summarized chat
in this local project for the returned CSV; create only after explicit user yes.
Use this handoff plus the fresh-validation document. GPT-6.1 Sol medium recommended
for the bounded semantic review; no model setting was changed.

**Previous continuation update (essential coverage):** User authorized the next
step after the fresh comparison. Implemented V5.2.3 locally in the existing
summarizer. See `docs/media-summary-essential-coverage-2026-12-04.md` and ignored
`data/reports/summary-essential-coverage-2026-12-04/review.html` / `review.json`.
Adds explicit consumption-safety cues to existing SAFETY; detects a bounded
WHEREFORE/ACCORDINGLY action block closed by SO ORDERED, prioritizes its opening
and requests linked sentences via existing context path. Last complete block is
a heuristic; multiple complete blocks require review. Missing recognized ruling
or safety coverage flags remain manual, with candidate text retained.
64 reviewed inputs compared against frozen V5.2.2 under adaptive and fixed-three:
five texts/results change in each setting, 59 unchanged per setting. GMA now
retains warning locations/conditions; FPHC court decision includes grant/reversal.
Three older court decisions gain operative orders, displacing some background.
Difficult court quotation issues and broader news-conclusion gaps remain.
All 256 exact-span/order/hash/nonempty/absolute-or-fixed-cap audits pass. Syntax
and whitespace checks pass; no tests, Excel writes, DB writes or deployment.
All 64 inputs are development data. Next: new frozen sample with all 64 excluded
and a new seed, not another claim of fresh evidence on these inputs. Model
recommendation: GPT-6.1 Sol medium; preserve settings unless user agrees to change.
All work remains uncommitted on the same summary branch.

**Previous continuation update (fresh CSV comparison):** User returned
`C:/Users/admin/Desktop/query 1.csv`. Completed a frozen eight-article comparison
of V5.2.1 and V5.2.2 without tuning. See
`docs/media-summary-context-holdout-2026-12-04.md` and ignored
`data/reports/summary-context-holdout-2026-12-04/review.html` / `review.json`.
All rows satisfy export checks and exact-title/body novelty against prior 56;
all eight publishers were already represented. Global seeded selection cannot be
independently reproduced without the server candidate pool. Original bytes,
source expectations written before generation, module snapshots and exact outputs
are preserved. Six candidate texts unchanged, two changed; four result records
change. Automatic/manual routing is 6/2 before, 5/3 after. Practical assistant
review: two usable limited overviews before, three after; Panay quotation repaired.
Five still need factual/editorial review. GMA omits warning locations/conditions;
OneNews loses final engagement stance; Supreme Court omits final grant/reversal
while retaining earlier denial. Automatic status is not factual approval.
Ombudsman loses a previously selected secondary context sentence: retention on the
earlier 56 inputs was empirical, not a universal guarantee. All 16 integrity audits
pass, manual candidates remain nonempty. About 0.1 seconds per eight calls per
version; no model inference, tuning, tests, Excel writes, DB writes or deployment.
Next: propose a bounded design using existing selection/coverage paths for material
outcomes and warning scope, before implementing; do not add a writing model or
retune this sample while calling it unseen validation. GPT-6.1 Sol medium is a
reasonable continuation choice; no model settings were changed. All work remains
uncommitted on `feat/media-summary-quality-research`.

**Previous export preparation (fulfilled):** The query at
`data/reports/summary-context-selection-2026-12-04/export-fresh-articles.sql`
uses all `common.lkup_media_source` rows, newest 100 eligible current records per
source, 80+ words and maximum 140,000 characters, excludes prior normalized title
and body hashes, and selects up to eight sources/articles with seed
`2026-12-04-v522-fresh-1`. The fixed-source SQL/plan remain preserved separately.
Read-only EXPLAIN succeeded; no database writes. The returned CSV has now been
preserved, checked and evaluated as recorded above.

**Previous continuation update (context selection):** Local summarizer is now
V5.2.2. See `docs/media-summary-context-selection-2026-12-04.md` and ignored
`data/reports/summary-context-selection-2026-12-04/review.html` / `review.json`.
Reused the existing bounded context path: recognized references request the
preceding usable sentence; matched multi-sentence double quotations form atomic
contiguous groups. Shared allowance remains two beyond adaptive target, maximum
ten; fixed counts remain hard caps. Unfittable groups retain text with review
flags. Malformed selected source marks warn without suppressing valid antecedents
or flagging unrelated later text. No ranking/model/source-specific logic added.
Compared 56 known articles under adaptive and fixed-three settings: eight adaptive
results changed, four texts; five fixed results gained flags, no fixed text changed.
Every pre-existing selected sentence is retained in that 56-input comparison;
this is not a universal guarantee (see the later fresh Ombudsman result above).
DTI counts and new GMA quote improve; new GMA still misses later explanatory
context. Older GMA input contains widget material and a partial translation;
Ombudsman long quotation remains manual. Source/span/order/cap audits and syntax
checks passed. This is development evidence, not fresh validation; known broader
coverage gaps remain. Candidate text remains nonempty for all manual results.
No tests, Excel writes, database access/write, backfill, commit, push or deployment
in this phase. Next recommendation: frozen fresh sample for the context change,
not more model stages. GPT-6.1 Sol medium is a reasonable continuation choice;
no model setting was changed. All current work remains uncommitted on the same
summary branch. Exact module snapshots and development passes are preserved.

**Previous continuation update (separate baseline evaluation):** Completed the
recommended eight-article V5.2.1 evaluation without tuning the implementation.
See `docs/media-summary-baseline-holdout-2026-12-04.md` and ignored
`data/reports/summary-baseline-holdout-2026-12-04/review.html` / `review.json`.
Seven read-only database sources plus one preserved live GMA article were selected
by a frozen rule; unavailable ADB/PTV pools caused a recorded pre-generation
source-priority amendment. Two results were usable limited overviews; six needed
review, five despite `AUTO_CANDIDATE`. The single automatic manual-review case
retains nonempty text. All eight exact-span and fingerprint audits passed; that
does not establish coherent context. Summarization calls totaled about 0.065 s.
The additional GMA page confirms exact widget-only removal with later narrative
retained. Do not call this sample a population accuracy estimate or independent
human evaluation. Next recommendation: bounded context-group selection research
in the existing summarizer, before another model/writer; no such change made yet.
These eight are now development evidence if used to design that change. No tests,
Excel writes, DB writes, backfill, commit, push or deployment. Recommend GPT-6.1
Sol medium for continuation; no model setting was changed.

**Previous continuation update:** The next input-repair package is complete; see
`docs/media-summary-input-repair-research.md`. Local summarizer version is now
V5.2.1, adding only protected `Usec.` / `Asec.` abbreviations to the V5.2 logic.
GMA's configured extraction excludes the verified related-story widget using
the existing XPath/join path, with a small extension for text-node joins in
`MediaSpider._extract_field`. Two actual GMA HTML layouts were inspected. The
48-article splitter comparison changed only the port-story summary. Eight new
Qwen requests all obeyed the cap, taking 345.8 seconds, but material context
failures remained in NBI, financial and court examples. Do not integrate Qwen or
add a writer. Input repairs remain local/uncommitted; no database backfill or
deployment occurred. No tests were run or modified; Excel remains untouched.
The report contains the next product-evaluation recommendation and limitations.
Exact evidence is in ignored `data/reports/summary-passage-selection-2026-12-04/input-repair/`.
The V5.2.0 description and fingerprint below describe the pre-repair baseline.

The pre-repair `intelligence/summary/mediaSummarizer.py` was V5.2.0, with SHA-256
`278d3a9596a8a73615e836b4ee371f7e4c50c17c95774b3f8f454dc5ab2e39af`.
It is an extractive summarizer: it selects existing sentences rather than writing
new prose. Its hybrid engine combines statistical ranking and explicit rules.

The product target is factual highlights in the source language, allowing more
length for critical context. Preserve who did what, allegations versus findings,
recommendations versus completed actions, latest outcomes, qualifications,
authorization findings, and relevant warnings. Multilingual support is desired
but not established by the English-oriented development work.

Flow: committed article title/body -> article post-processing -> summary plus
independent adverse-news prediction -> saved analysis. The inspected classifier
and named entity recognition (NER, detection of people/organization mentions)
consume title/body independently, rather than consuming the generated summary.
Summary errors still matter to people interpreting the displayed highlights.

See `docs/media-summarizer-quality.md` for the V5.2 design and limitations. The
48-article development comparison changed seven texts; both versions produced
42 AUTO_CANDIDATE and six MANUAL_REVIEW results. These statuses are screening
outcomes, not accuracy scores. The articles are development data, not unseen
validation. No production replacement or quality acceptance has been established.

## Latest research state: later than the quality note

Relevant old chat: `01a22bd5-a73f-7c91-8342-55605ddd0fe6`.
The November 30 conversation continued into local Qwen experiments after the
V5.2 work documented in the quality note. Do not restart at the older V5.1 handoff.

The user explored replacing/improving the model and flow, while explicitly keeping
application code unchanged. Direct generation and structured fact extraction
confused actor roles and legal outcomes. Attaching exact quotes did not guarantee
that the resulting claim was supported by those quotes.

The latest completed experiment compared `qwen3.5:4b` on DOJ record `540` and court
record `202803`, using both structured facts and source sentence selection.
The 4B fact extraction improved the DOJ recommendations but still confused court
roles and omitted final outcomes. Passage selection recovered important court
outcomes but exceeded the sentence budget. It is a promising research direction,
not an accepted replacement. Historical four-request elapsed time was about
7.3 minutes; this is not a fresh benchmark or production throughput estimate.

All three models were confirmed installed through the local Ollama inventory on
December 4; Ollama is the local model-serving application. Their digests match
the archived inventory:

- `qwen3.5:4b`: `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`
- `qwen3.5:2b`: `0689d44085e06d165161a8a9a1731344278cfb5aade63a3c3dbdb48ab54b130a`
- `qwen2.5:14b`: `7cdf5a0187d5c58cc5d369b255592f7841d1c4696d45a8c8a9489440385b22f6`

The project interpreter starts successfully at `vv-env/Scripts/python.exe`
(Python 3.11.9). No installation or model download was needed. Initial preparation
did not measure fresh inference memory/latency; subsequent measurements belong to
the passage-selection report. The 14B model previously lacked sufficient free
RAM for a comfortable run. The 2B and 4B models use different quantization
(numerical weight compression), so differences cannot be attributed to size alone.

## Recovered inputs and experiment evidence

The original `C:/Users/admin/Desktop/sample_media_record.csv` is absent, and no
matching entry was found in the backup file manifest or supplemental archives.
Do not claim the original CSV was restored.

All 48 title/body pairs were recovered from the preserved `review.html`, without
changing the existing report. They are saved under:

`data/reports/summarizer-rd-01a22bd5/migration-recovery-2026-12-04/`

- `articles-recovered-from-review.jsonl`: one article per line with ID, source,
  title, body, body fingerprint, and origin. This is recovered data, not the CSV.
- `last-4b-experiment-historical-command.txt`: archived command text for inspection;
  its hard-coded Desktop CSV path must be adapted before reuse. Do not blindly run it.
- `last-4b-experiment-historical-output.txt`: recorded output, not a new inference run.
- `recent-research-messages.jsonl`: final 16 user/assistant messages with metadata.
- `provenance.json`: origin and verification details.

Recovered bodies for `540` and `202803` exactly match the original body hashes
recorded for both tasks in the final 4B experiment. Other recovered bodies have
not all been compared with historical inference-input hashes. The recovery
directory is inside the existing ignored research-report tree; preserve it
separately when moving machines. Existing `baseline.json`, `candidate.json`,
`comparison.json`, and `review.html` remain unchanged.

## Concrete next work package

**Update after user-authorized continuation:** The six-article comparison and one
focused SEC revision are now complete. See
`docs/media-summary-passage-selection-research.md` and the ignored side-by-side
`data/reports/summary-passage-selection-2026-12-04/review.html`. Four original
outputs were qualitatively usable; the SEC warning omission and port-story
contamination were material defects. The focused revision restored the warning
but lost other central findings. Keep V5.2; no writing-stage or production
replacement was integrated. The six original calls took 310.7 seconds; the SEC
revision took 49.6 seconds. The following numbered package describes the original
plan; the research report now supplies the findings and revised next decisions.

The user also authorized keeping manual-review candidate text. The post-processing
service now saves available text for AUTO_CANDIDATE and MANUAL_REVIEW with status
and flags preserved. A frontend can use the status as its review tag. No database
backfill or production run occurred. No tests were run or modified; no commit or
push was requested. All work remains local and uncommitted.

Continue research on 4B passage selection, returning sentence IDs and retrieving
original passages. This avoids rewriting a recommendation into a completed action,
but can still omit context or choose too much text. Validate both completeness and
length; never silently truncate away material outcomes just to satisfy the budget.

1. Recheck current available memory before loading a model. Use recovered inputs
   with their recorded fingerprints; retain exact prompts, settings, model digest,
   responses, errors, and timing for any new experiment.
2. Extend the comparison to the other six reviewed records: `32493`, `28651`,
   `31076`, `41`, `179200`, and `179116`. Check exact bodies against the old
   comparison evidence where available before making matched-run claims.
3. Keep the original conditions as the comparison starting point: temperature 0,
   seed 42, context 8192, four threads, thinking disabled, and evidence-selection
   output budget 400 tokens. The prior selection contract allowed at most eight
   unique sentence IDs and at most three per field. Fields were identity context,
   main event, latest outcome, and material qualification. The archived command
   contains the exact prompt/schema. Report violations as failures.
4. Review names/roles, warnings, figures, negation, and latest outcomes separately
   from JSON validity and quote matching. A valid ID or exact quote does not prove
   the complete story is preserved. Keep decision-maker, affected party, payer,
   and recipient separate if structured fact research resumes.
5. Only consider a writing stage after evidence selection proves adequate. Compare
   against V5.2 and then reserve new articles for independent validation. Broader
   sampling, multilingual evaluation, production integration, and speed work remain
   separate decisions; do not infer acceptance from these development examples.

Model recommendation for the next design/comparison work: GPT-6.1 Sol, medium
effort, because evaluating actors and procedural outcomes requires multi-document
judgment. GPT-6.1 Terra, medium effort, is sufficient for narrow file/inventory
checks. These are recommendations only; no model setting was changed.
