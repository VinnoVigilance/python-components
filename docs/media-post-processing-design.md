# Media Post Processing Design

Media post-processing starts after ingestion commits to `core.media_record`. It generates summaries and runs the adverse-news prediction model once in the post-processing flow. It saves the article analysis in `core.media_record_post_process`. A later consumer can combine current core article data with the active analysis.

## File placement

The following paths show the implementation responsibilities. The pipeline uses the existing server tables.

| File or directory | Responsibility |
| --- | --- |
| `pipelines/mediaPostProcessingPipeline.py` | Callable entry point. Validate the run mode, select and page through work using the repository, pass bounded batches to the service, and return run totals. |
| `services/adverseMediaPostProcessPipeline/mediaPostProcessingService.py` | Translate canonical article records into processor inputs, call both processors, build the payload and manifest, and apply the hash comparison and write policy. Own the transaction for each article. |
| `repositories/mediaPostProcess/mediaRecordPostProcessRepository.py` | Execute SQL for core and delta reads, source lookups and locks, and result lookup, expiry and insertion. Use the service's transaction for writes. |
| `intelligence/summary/mediaSummarizer.py` | Existing summarizer implementation. It selects sentences from article text and does not depend on normalization or the database. |
| `intelligence/adverseStatus/predictor.py` | Load and verify the frozen adverse-news model and expose batched prediction. |
| `intelligence/adverseStatus/models/adverse-news-word-char-lsa200-rbf-svm-v1/` | Versioned model bundle. Keep training, evaluation and offline CLI code on the research branch. |

Call the pipeline from Python for the initial implementation. The pipeline owns the predictor for the duration of the call and gives the service access to it for scoring. The downstream table described below consumes the saved result.

From the repository root, with the intended database configured, call the pipeline using the project Python environment:

```powershell
python -c "from pipelines.mediaPostProcessingPipeline import run_media_post_processing; print(run_media_post_processing('initial'))"
```

Use `incremental` after delta generation completes, or `reprocess` to recalculate the current core population. The defaults are 100 database rows per page and one million title and body characters per processing batch. A single larger article is processed alone and keeps its full text. The model loads on the first batch of current candidates. The returned counts and timings cover the scan, model load, combined preparation, writes, and overall scoring throughput. Calculation or database exceptions stop the call. Previously committed results remain available and a rerun compares their hashes before writing again.

The pipeline decides **which records to process**. The service decides **what a record produces and whether it changes the stored result**. The repository executes the required database operations. Calculate summaries and predictions outside the write transaction. Inside it, lock and recheck the source and active result, then compare and write. This avoids holding database locks during model inference and covers an article version changing between selection and write.

## Configured quotation formatting in pre-normalization

HTML-to-text conversion and optional quotation formatting belong to the existing
`HtmlToTextHandler` in `transforms/preNormalization.py`. Format parsers extract
records, normalization prepares text, mapping places it into the canonical
article, and the unchanged summarizer selects from the saved body.

### Rule configuration

Options belong in the existing pre-normalization workbook rule, not source YAML.
In `data/rules/mediaPreNormalization.xlsx`, sheet `Sheet1`, locate the existing
row for source `INTERAKSYON_POLITICS_ISSUES`, entity `Media`, field
`content.rendered`, normalization type `html_to_text`, and target
`PreparedBodyText`. The user's updated workbook supplies the following JSON in
its `normalization_rule` cell (E35 when inspected):

```json
{"quotation_selectors":["blockquote#class=twitter-tweet"],"attribution_pattern":"(?m)^—\\s+.+\\(@[^)]+\\)[^\\n]+$"}
```

This is the literal single-cell value, not TSV serialization. Preserve the
quotes and doubled backslashes: JSON decoding converts the backslashes into the
regular expression expected by the handler. Paste into the cell's edit mode or
formula bar. No new row, column, mapping field, or source YAML option is needed.
The workbook is maintained manually by the user. This nonblank rule activates
quotation formatting for Interaksyon; blank rules retain ordinary conversion.

The handler decodes nonblank rule text as a JSON object and validates its options.
Blank rules and an empty object retain ordinary HTML conversion. Malformed JSON,
a non-object JSON value, and unknown option names raise clear errors. Existing
pre-normalization engine and service interfaces remain unchanged; there is no
configuration injection or special in-memory rule replacement.

The output uses ordinary quotation punctuation, for example:

```text
“First sentence of the post. Second sentence of the post.”
— Example News (@ExampleNews), April 19, 2018
```

The existing Inscriptis library converts the article and locates selected
containers in one conversion. Selectors use Inscriptis annotation syntax, not
CSS or XPath. Each selected container must contain statement text followed by a
signature matching `attribution_pattern`. That expression checks layout, not a
verified author identity. Source wording is retained apart from whitespace and
added quotation punctuation. Original HTML remains preserved by the existing
separate target field.

### Flow and ownership

```text
Acquisition downloads or supplies a record
  -> format parser extracts records
  -> existing Excel html_to_text rule supplies JSON options to HtmlToTextHandler
  -> PreparedBodyText
  -> existing mapping to Content.BodyText
  -> existing post-normalization and storage
  -> unchanged summarizer selects from the saved body
```

The conversion runs once. Source YAML contains no quotation configuration, and
services do not interpret quotation settings. No standalone HTML parser,
parser-side formatting, special loaded-record routing, preparation validation,
or duplicate-conversion skipping is needed. No separate annotations are stored.

### Summarization and limitations

Post-processing reads ordinary saved article text. It does not load source YAML
or reconstruct HTML. The summarizer remains at the pre-feature V5.2.7
implementation, SHA-256
`48bf2c8264768e9118577c9ba49ac33bf4ecbcfd0aebd89bd9a5e57d61d5913f`.
Its existing quotation handling and ranking decide what to select. Formatting
does not guarantee that the summary retains every quotation's author or complete
text. Long quotations can still produce partial excerpts with manual-review
flags. Ordinary quotation punctuation also changes the predictor's body input;
model behavior was not evaluated.

Supported layouts contain post text and attribution inside the same selected
HTML container. No remote content is fetched. Iframe-only embeds and containers
matching no selector are not recovered. For non-null input, invalid options,
non-string HTML, overlapping containers, unrecognized signatures, or exceeded
limits raise normalization errors rather than silently dropping content. Existing
null handling is retained. Defaults are one million HTML characters and 100
containers, configurable as `max_html_chars` and `max_blocks`.

Existing saved articles require ingestion reprocessing and then post-processing
to receive changed formatting and summaries. This code does not backfill database
records by itself.

### Saved-sample inspection

Read-only saved-sample inspection on December 5, 2026 covered 11 existing fixture
articles plus API content for media records 309176 and 309191. Those record IDs
differ from API publication IDs. All six embedded posts retained their content
and attribution. Nine articles without selected containers kept their original
body and summary. Record 309176's summary stayed unchanged; record 309191's
selected Philippine Star post included its author and date. Fixture 320295 still
produced a partial quotation with `QUOTATION_CONTEXT_NOT_SELECTED` and
`UNBALANCED_QUOTE_EXCERPT` manual-review flags, an existing summarizer limitation.

Moving conversion from the JSON parser into pre-normalization preserved canonical
articles and summary results on all 13 inputs. Switching options from YAML to
JSON rule text also preserved canonical articles, summary text, status, and flags
on all 13 inputs. This last inspection placed the proposed cell text only in the
in-memory copy of the workbook rule; the workbook itself remains unchanged.
The blank workbook rule was separately observed to retain ordinary conversion.
Those observations preceded the user's workbook update. The committed regression
tests cover handler options, quotation boundaries, ordinary HTML conversion, and
the actual workbook-to-canonical-body flow. They do not download remote pages or
backfill database records.

## Summary migration

Post-processing generates its own summary from committed `Content.Title` and `Content.BodyText`, even when `Content.Summary` exists. Existing core summaries can be older generated values, and the payload does not establish whether they came from the source. Keep the existing summarizer and parameters initially (`engine="hybrid"`, `sentences=0`, which chooses length adaptively). Store available candidate text for both `AUTO_CANDIDATE` and `MANUAL_REVIEW`, retaining the status and the summarizer flags in the manifest. Consumers should display review candidates with a manual-review tag, rather than hide their text or imply approval. Store null text for `MISSING_BODY` and when no candidate was produced, including no usable sentences or an input whose individual sentences all exceed the processing limit. Inputs longer than 140,000 characters use repeated bounded sentence selection (V5.2.8); their available text is always a `MANUAL_REVIEW` draft. Preserve source order and original cleaned-source offsets. Reduction stops after at most 32 passes or when no progress is made; skipped oversized sentences and truncated fallback output carry explicit flags. Manual-review status does not establish semantic completeness: interview attribution and final legal outcomes can still be lost. Existing shorter-input routing remains unchanged. Do not invent a summary or substitute the full source body in those cases. A processor exception fails the calculation and must preserve the previous result. This retention change applies when articles are processed again; it does not backfill existing database rows by itself.

Current summarizer version is V5.2.10. It recognizes partial grants and modified decisions, preserves the complete recognized final-ruling sentence, and flags the narrow SO ORDERD closing variant without rewriting source text. Generic transitions such as Accordingly require supporting local ruling wording before triggering an unrecognized-order warning; explicit WHEREFORE openings and recognized closing markers retain their safeguards.

Verification on 2026-12-13: 48 relevant unit tests passed. On 105 previously reviewed articles with identical cleaned inputs and production settings, 104 match V5.2.8 in text, status and flags. The remaining court article retains the previously omitted final ruling and is routed to manual review. Two V5.2.9 advisory false alarms are removed. All selected sentence positions match the cleaned source. This is regression evidence, not unseen factual-quality validation or deployment approval.

Post-processing calls the existing summarizer after ingestion. The normalization handler no longer dispatches `GENERATE_MEDIA_SUMMARY`. Remove the retired rule from `data/rules/mediaPostNormalization.xlsx` when applying the workbook change. Source-provided summary mappings and the existing ingestion hash algorithm are preserved.

## Adverse news prediction

The local `research` branch at `6f97dba0` contains `research/adverseNews/v1/code/score_articles.py` and the frozen bundle. Reuse its full-text inference: title and body feed word and character features, then a 200-dimension text representation and a support vector machine. The score is a signed decision margin, not a probability. The research threshold is zero. Record the source name in the processor manifest when available. Source identity never gates scoring. The predictor uses the title and body. Use the original body for prediction independently of the summary. Preserve the research input requirement for nonblank title and body, and emit an explicit skipped status when either is missing.

The research release is a review-assisted pilot. Every article requires review, including negative scores and articles skipped for missing text. On the completed 35-article UK_GOV comparison the model found four of eight GPT-labeled positives, and the separate 400-article review was unfinished in this snapshot. Represent the positive or negative label as a **model prediction**, not a final adverse determination. The existing risk category classifier serves a separate classification task.

The research model is a Git LFS object of 132,527,744 bytes. The local object matches SHA-256 `eb5829ac409f02d79bd161d973574f82141eaf7bde512da2164987c487df05da`. Package the real artifact using Git LFS and verify its checksum before loading. The repository and research requirements specify matching NumPy, SciPy, scikit-learn and joblib versions. Compare runtime outputs with the research scorer for the same complete articles, including score and threshold decision.

Each pipeline run owns one predictor. Verify and load the versioned model once when there are eligible articles to score, reuse it for all batches, and release model and batch references when the run exits, including on failure. Keep the predictor out of module-level caches and returned run results. In a persistent Python session, releasing the model makes its memory available for reuse, but the Python or native allocator may retain some memory for the process. If operation requires all process memory returned to the OS at run end, call the same pipeline from a short-lived Python process.

Bound inference batches by article count and total text volume while preserving full article text. The research scorer batches in groups of 100, which gives a comparison point. Start with one process. Verify and load the model before the first result write for a run that needs prediction so a load failure cannot leave partially updated results.

Return a compact performance summary with run totals. Measure elapsed time for model verification and load, database reads, summarization, model inference, and database writes. Track rows scanned, articles scored, rows written, and scored articles per second. During profiling, sample process RAM before model load, after load, during representative batches, and after cleanup. Use a process-wide memory measure so model memory allocated by native libraries is included. A sampled maximum is an estimate, and the artifact size on disk is separate from working memory. Compare batch sizes on the same representative articles using throughput and memory together before choosing a default. Keep normal logging at batch and run level.

## Proposed article output and downstream consumer

An example `analysis_payload` for a UK_GOV article is:

```json
{
  "summary": {"status": "AUTO_CANDIDATE", "text": "The regulator announced a new enforcement action."},
  "adversePrediction": {
    "status": "SCORED",
    "modelPositive": true
  }
}
```

Hash the summary and decision fields, with execution timestamps excluded. Store the model version, artifact checksum, threshold, score, review requirement, source name, summarizer version, settings and flags in `processor_manifest`. The score is outside the hash: a score-only change does not create a new row, so its manifest continues to describe the last saved payload. A skipped prediction has a status that distinguishes missing input from a scored negative.

The implemented `MediaPostProcessingService.prepare_batch` accepts core rows containing `id`, `vv_media_id`, `version_no`, `media_payload` and the resolved `source_name`; it returns their prepared table fields in the same order. It uses the predictor instance supplied by its caller, discards large summarizer intermediates per article, and performs no database writes. A calculation error propagates for the batch; the future caller must report failures and must not write an incomplete result. Media configuration identifies each dataset by its dataset code, such as `UK_GOV_NEWS_COMMUNICATIONS` or `DOJ_PH_NEWS`. The core record retains its dataset ID and source ID for database relationships. For the processing manifest, the repository uses the source ID to read the descriptive source name from `common.lkup_media_source`; that name is not used to identify the dataset. Verify the deployed dataset codes and lookup relationships before a run. Run-level batch and memory limits remain integration work.

`save_result` checks the prepared hash and opens one transaction per article. It locks the exact current core row before inspecting the active result. This uses the same core-row lock as ingestion and serializes post-processing writers even when no result exists yet. It returns `STALE` if the source version is no longer current, `UNCHANGED` for a matching hash, or `INSERTED`/`UPDATED` after a write. PostgreSQL's transaction timestamp supplies the same time to expiry and insertion; an error rolls both back. The pipeline counts stale sources and logs unexpected actions and invalid references. DELETE actions bypass the processors and expire the active result when it is not newer than the referenced source version.

The downstream table should join the current core article to the active analysis by `vv_media_id` and preserve both source version references where useful. The target table name, schema and refresh mechanism still need definition. Its inputs can change independently. For example, if only an article's publisher metadata changes, the core version can advance while an identical analysis remains linked to the previous core row. A downstream table that refreshes only when post-processing inserts a row would miss that core change. Give the downstream refresh access to changes on both inputs, or rebuild the relevant projection from both when it runs.

## Run modes

| Mode | Input | Behavior |
| --- | --- | --- |
| Initial | Current, non-deleted articles in `core.media_record`, in bounded batches | First population of an empty destination. Complete the full initial load before running incremental. |
| Reprocess | The same current, non-deleted core article population as initial | Recalculate with the deployed processors. Insert missing results, skip matching hashes, and version changed results. New inserts can move the next incremental start date. |
| Incremental | `delivery.media_daily_delta_actions` from the latest destination insertion date through the current database date, inclusive | Scan in bounded batches. For an ADD or UPDATE, use the exact core version referenced by the delta and apply the shared result write rules if that version is still current. |

A failed or capped initial run is incomplete. A retry is recovery of the original work, not a fourth mode.

## Delta contract

VVIF Data Insertion Guideline v1.6, PDF pages 41–50, specifies **watchlist** daily deltas. It selects core versions inserted on the effective date, groups by stable member ID, and emits the final synchronization action and exact core row for that member that day. It neither compares full snapshots nor emits every intermediate version. It can generate a historical date, regenerate a day transactionally, or complete a day with zero changes. Pages 67–80 describe media ingestion and do not specify an equivalent media generator contract.

Media ingestion inserts new article versions and closes replaced versions. The checked application code contains no media removal path. The media delta schema permits ADD, UPDATE and DELETE. The application calls the deployed generator, so review its definition and observed action counts before drawing conclusions about what it emits. Media post-processing and media risk expire the active result for a valid DELETE delta and retain its history.

The shared window policy in services/common/incrementalDeltaScan.py gets the latest insertion date from a module's destination repository and the current date from PostgreSQL. Each repository owns its SQL and table names. The incremental service yields each calendar day in the inclusive window in order. Both pipelines finish paging one effective date before moving to the next. For example, a November 13 start and a November 15 end scan November 13, 14 and 15 in order. Media risk uses the same start rule on regular runs and preserves explicit replay and interrupted-date recovery. An empty destination requires an initial load unless media risk has explicit recovery work.

Coordinate with delta generation because pagination is not a snapshot of a regenerating table.

## Result identity and writes

Use `vv_media_id` to find the current destination result. Use `media_record_id` to read the exact source row and retain it, along with `media_version`, as provenance for the result that was saved. The ingestion guideline's risk example on pages 63–65 looks up the active result by stable ID and treats an equal result hash as a no-op. The actual media risk job also looks up by stable ID, but its no-op additionally requires the exact same source row and version. Post-processing deliberately follows the requested payload-only comparison.

Hash the canonical `analysis_payload` with the existing `utils.hashing.calculate_record_hash` and store it in `post_process_hash`. Compare against the active row only:

| Existing active result | Action |
| --- | --- |
| None | Insert the calculated payload, hash, processor manifest, article ID and source version. |
| Matching hash | No insert and no update. The saved source version and manifest still describe the last changed result. |
| Different hash | Set the previous row's `to_date` and `is_current = FALSE`, then insert the new row with the same timestamp as `from_date`, null `to_date`, `is_current = TRUE`, and its own processor manifest. Do both in one transaction. |

The November 18, 2026 ALTER script removes the generated expression from `is_current` in both `core.media_record_post_process` and `core.media_member_post_process`, making it a writable Boolean with `DEFAULT TRUE` and `NOT NULL`. Apply that schema update before deploying this writer. The application explicitly sets `is_current = FALSE` together with `to_date` on expiry and inserts new results with `is_current = TRUE` and null `to_date`, following the media ingestion and risk repositories. Keep the old payload, hash, manifest, source identity, and creation timestamp unchanged. There is no member post-processing writer yet. The supplied SQL is design reference material. The original table design's index is on `media_record_id`. Verify the deployed index and check for duplicate current rows by `vv_media_id` before the first run. The application uses the existing server table. Serialize writes by logical article and recheck source and result state inside the transaction, including the case where no destination row exists yet.

The ALTER changes the column definition; it does not repair rows expired by an older writer after the expression was removed. Inspect existing rows for disagreement between `is_current` and `to_date IS NULL` before resuming a previously affected database, and reconcile them separately. The code fix applies to subsequent writes.

Example: article 410 moves from core row 9001 to 9008. If the analysis is unchanged, keep the active result linked to 9001. Read today's analysis by stable article ID; do not require the saved source row to equal today's core row. If analysis changes, close the old result and insert the new one linked to 9008. A processor version change alone does not create a result row when the payload is identical.

ADD and UPDATE run both processors for the current source version and compare the payload hash before writing. DELETE expires the active result by stable article ID, setting both `to_date = NOW()` and `is_current = FALSE`. A repeated DELETE with no active result leaves history unchanged. A DELETE for an older version cannot expire a newer active source or result.

## Before the first run

On November 16, 2026, the three post-processing modes passed a local PostgreSQL run in a disposable database with synthetic core and delta rows, the supplied article table design, and the actual summarizer and adverse-news model. Initial scored and inserted two articles. Reprocess scored both again and wrote no rows because their hashes matched. Incremental selected November 14 through November 16 with one delta per date and IDs decreasing across the dates. With a page size of one, it processed all three actions, scoring two articles, inserting one result, replacing one result with a different hash, and expiring one result. The final checks found two current rows and two expired historical rows. A final reprocess made no further writes. The disposable database was removed after validation.

Additional post-processing write checks confirmed that the same payload hash across core versions leaves the current result unchanged, stale saves and deletes are rejected, and a deliberately failed replacement insert rolls back the preceding expiry. A successful replacement sets the old end and new start to the same timestamp. Repeating a valid DELETE makes no further changes.

Media risk passed a separate local PostgreSQL run with its real classifier and synthetic rows. Initial inserted two assessments. Incremental scanned November 13, 14, 15, and 16 in order, even though delta IDs decreased across dates. It processed UPDATE, an empty day, DELETE, and ADD respectively. Replaying November 16 inserted no duplicate. The final history contained two current and two expired assessments. Both disposable databases used for these additional checks were removed.

The configured local `vinno_vigilance` database contained 19,057 core media rows, 18,867 marked current, and an empty delta table. The supplied SQL created both post-processing tables locally. A full initial run stopped with PostgreSQL reporting `out of memory for query result`; no results were written. A later read-only check successfully fetched the first page at sizes 1, 10, and 100, so the cause was not isolated.

An isolated local database used 12 existing core articles and their source mappings with the supplied destination SQL. Initial scored and inserted the 11 articles marked current for that run. Reprocess rescored all 11 and left their results unchanged. For incremental, three controlled deltas covered November 14–16. UPDATE pointed to a new version with missing body text and replaced the prior scored result, DELETE expired a result, and ADD inserted a result. The final table had 13 rows, 11 current, with one current result per stable article ID. The isolated database was removed. This verified the consumer against existing article data and controlled deltas. Full-volume local processing and the intended server's deployed delta generator and destination schema still require verification.

1. On the intended database, inspect the deployed generator definition read-only:

   ```sql
   SELECT p.oid::regprocedure AS routine, pg_get_functiondef(p.oid) AS definition
   FROM pg_proc p
   JOIN pg_namespace n ON n.oid = p.pronamespace
   WHERE n.nspname = 'delivery'
     AND p.proname = 'generate_media_daily_delta_actions';
   ```

   Check the business-day timezone and date filter, grouping key, latest-version selection, ADD/UPDATE/DELETE mapping, same-day regeneration behavior, and where generation completion is recorded. Inspect two completed dates and trace representative delta pointers to core. Distinguish a confirmed empty day from a missing day using upstream run status.

2. Inspect the installed post-processing table and indexes. Verify one article through both processors, confirm whether the downstream table requires the model margin, and confirm the table name and field mapping. Member output needs a separate stable extracted-member identity and is pending its contract.
3. On a non-production database, record counts and outcomes for initial, same-input reprocess, changed-output reprocess, and an incremental scan over multiple dates in the inclusive window. Verify that replay causes no duplicate current rows, superseded inputs cannot replace current results, DELETE expires only the matching active result and keeps its history, and a failed write leaves the previous result intact. Record commands and results in the runbook once the implementation and target are available.
