# V5.2.7 staging pilot: inspected integration and display contract

## What is already implemented

Inspection on 2026-12-05 found that `MediaPostProcessingService.prepare_batch` already retains nonempty summary text for both `AUTO_CANDIDATE` and `MANUAL_REVIEW`. No additional summarizer change or duplicate summary store is needed for visibility. The service stores status/text in `analysis_payload.summary` and settings/flags in `processor_manifest.summarizer`. It generates its summary from `Content.Title` and `Content.BodyText`; it does not depend on an older `Content.Summary`.

The repository persists these fields in `core.media_record_post_process`. Its active analysis is resolved by stable `vv_media_id`. The article payload already contains top-level `URLs`, an array with `URL` and `URLType` fields; the supplied exports include `URLType: Article`. This Python ingestion/post-processing repository has no display application or frontend package manifest. Therefore, the remaining presentation change belongs to its consuming application; this inspection cannot verify that application's existing behavior or deployed staging rows.

The checkout is currently `fix/media-source-body-cleanup`, rather than the earlier research branch. Existing local changes were preserved. No branch switch, pull, code edit or database action was performed.

## Minimum pilot display

| Element | Existing input | Display behavior |
| --- | --- | --- |
| Title | Current core `media_payload.Content.Title` | Article heading |
| Summary | Active `analysis_payload.summary.text` | Display nonempty candidate text for both candidate statuses |
| Structural status | `analysis_payload.summary.status` | `MANUAL_REVIEW`: “Manual review required”; `AUTO_CANDIDATE`: “Draft — automatic checks passed” |
| Source | Core `media_payload.URLs` | Link available Article-type HTTP/HTTPS URLs; do not infer a URL from a headline or silently select an attachment |
| Flags | `processor_manifest.summarizer.flags` | Available in review details; do not substitute adverse-news flags |
| Provenance | Current/processed record IDs and versions | Expose which source version produced the summary and whether title/body still match |
| GPT assessment | Existing local pilot assessment artifact | Separate label: acceptable, borderline, needs correction, or not reviewed; do not infer from structural status |

Render summary/source content as plain text with normal escaping. If text is null/blank, show “Summary unavailable” with the actual status; do not manufacture a summary or substitute the complete body. If a valid source URL is missing, show that it is unavailable rather than create a broken link. An existing adverse-news prediction's `reviewRequired` describes a different task and must not be used as the summary's GPT review decision.

All pilot candidates require meaning review, including automatic candidates. “Acceptable” is a contextual GPT assessment, not a human label or a guarantee. Keep borderline qualifications visible. Correction candidates can remain visible as drafts but must not be presented as approved standalone accounts. The pilot has no automatic publication step in this repository.

## Version relationship and example

A stable ID identifies the article across versions. A core row ID identifies one saved version. An active analysis can legitimately still refer to an older core version when article metadata changes but its analysis output remains identical. Joining current core and active analysis on stable `vv_media_id` preserves visibility; requiring equal core row IDs would hide valid results.

For example, core row 9001 produces a summary. Row 9008 later changes publisher metadata while title and body remain identical. Keeping the same summary is reasonable; show the current source link and retain both version references. If title/body changed, the same join alone does not establish that the summary describes the new body. Show the processed source body alongside the candidate and flag that provenance requires review. A title/body match only establishes input alignment; it does not establish summary quality or reproduce the algorithm checksum. The current manifest stores version/settings, not a cryptographic implementation hash.

Do not change the summary schema, status values or post-process hash just to add display labels. Keep GPT semantic review separate from existing structural routing. There is no persisted GPT review table or automatic GPT invocation in the inspected article-summary path. Reusing the existing local reviewed report avoids introducing a new runtime dependency for this pilot. Persisting and automating review later would be a separate design decision.

## Concrete staging check

Run [the read-only staging inspection](media-summary-staging-pilot-inspection-2026-12-05.sql) in the staging PostgreSQL query editor. It targets the eight Query 6 stable IDs and combines current title/body/URLs with active summary/status/flags and the processed body. Missing article/analysis rows stay visible; duplicate current/active rows are exposed rather than silently resolved. It reports title/body alignment separately from semantic review. It performs no inference, recalculation, backfill, schema change or writes. It has not been executed against staging in this chat.

Export the result grid as UTF-8 CSV with headers and complete text cells if review of actual staging data is needed. A successful query with missing analysis does not mean the summarizer failed: local research outputs were never written to staging. Existing manually routed rows with null text may predate the retention change; the change applies on reprocessing and does not backfill them automatically. Do not start a full reprocess solely to inspect this pilot.

The local eight-case reviewed preview already exists at `data/reports/summary-v527-fresh-query6-2026-12-05/review.html`, with raw judgments in `assessment.json` beside it. Preserve its original-source provenance; do not attach its labels to a newer body or a different summary merely because the stable ID matches.

## Smallest remaining changes and ownership

1. In the consuming app, render the existing summary text for both candidate statuses, the explicit draft/manual-review badge, and existing article link. If these already render correctly, no display change is needed.
2. During the bounded pilot, show the supplied contextual review separately, bound to the exact reviewed source and candidate. The existing report already demonstrates this; no production GPT integration is needed to inspect it.
3. Surface source-version differences and missing summaries. The inspection query provides a concrete field contract without adding database objects.

Backend candidate retention is already present locally. Whether it is deployed, which consuming repository owns the screen, and what the actual staging rows contain remain unverified. No new resource-intensive model, training, source-specific summary repair or rule patch is proposed. No Excel files were changed; no tests, server queries, commits or deployment were run.
