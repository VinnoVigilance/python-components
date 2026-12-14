# V5.2.3 fresh local validation and pending server sample

Prepared and reviewed 2026-12-04. No implementation tuning in this phase.

## Outcome

Completed a frozen comparison on seven new general articles from the project-configured database. All seven candidate texts, statuses and flags are identical between V5.2.2 and V5.2.3. None exercises the new operative-ruling or consumption-safety rules, so targeted validation remains outstanding. This shows no output changes on these seven inputs, not general non-regression or proof that the new rules work on unseen cases.

Assistant source-based review finds two usable limited overviews, four needing review and one input-limited case. Six results are automatic candidates and one is manual. Automatic status remains a mechanical routing signal, not factual approval. No population accuracy estimate or independent human review is claimed.

## Sampling and frozen evidence

Before retrieval, froze the plan, source-selection seed, existing exclusion sets plus all 64 development articles, and exact V5.2.2/V5.2.3 modules. The query uses all lookup sources, examines the newest 100 current nondeleted records per source, requires nonempty title, at least 80 normalized body words and at most 140,000 original body characters. General sample selects up to eight sources/articles using seeded hashes. Additional challenges select up to two court-cue and two consumption-safety-cue articles separately, excluding the general sample. Source cues do not constitute truth labels. A record matching both cues can appear twice and must be reviewed once with its cohort memberships retained.

Seed: `2026-12-04-v523-fresh-1`. Exclusions contain 60 unique normalized-title and 68 normalized-body MD5 fingerprints, preserving historical pre-repair versions as well as current development bodies. MD5 here identifies exact normalized duplicates, not semantic duplicates. PostgreSQL/Python whitespace, locale or case handling can differ; returned rows were checked locally.

A read-only repeatable-read transaction successfully retrieved seven general rows from the configured database, whose lookup has 12 sources. No eligible additional challenge rows were returned. No replacement selection was performed. We have not established that this database matches the user's expanded server database. Connection initially failed under restricted network permissions; the permitted read-only execution succeeded. No credentials were printed or changed. Transaction read-only was confirmed and the connection rolled back/closed after retrieval.

All rows satisfy local eligibility, seed, exported word-count/hash and known-title/body exclusion checks; all seven IDs and exact bodies are distinct. Read the full supplied bodies and saved material-fact expectations before either output was generated. No source fetch, cleanup or article replacement occurred during comparison. The PCIJ body appears partial, which is an input limitation rather than grounds for choosing an easier article.

## Per-article review

| Source / record | Practical review | Reason |
|---|---|---|
| DTI / 1201 | Usable limited overview | Preserves value, 101 tires, nine noncompliant firms and 48-hour response deadline. Certification boilerplate is verbose but the principal event is clear. |
| Interaksyon / 9613 | Needs review | States philanthropy has limits, but omits the public-revenue mechanism and proposed inclusion of private foundations in wealth taxation. Main argument is unexplained; the proposal is not enacted policy. |
| Ombudsman / 9661 | Needs review | Retains press/date framing, complaint allegation and generic warning; misses administrative dismissal and permanent disqualification of Boniel-Maglasang. Existing language flag routes to manual without specifically detecting that omission. |
| US Treasury / 18963 | Needs review | Preserves designation and arrest but misses US-person transaction prohibition and freezing of assets under US jurisdiction. Generic criminal-penalty text is selected instead. Archived-source framing survives; no current sanctions-status assertion. |
| PCIJ / 1233 | Input-limited; needs review | Body appears to end after the first numbered finding and contains JavaScript. Summary omits L.A. Clamor, Discaya and P13.4 billion, leaving the title-specific finding vague. Cannot judge full published-article coverage from this body. |
| SEC / 1071 | Usable limited warning overview | Preserves MOVIE DADDY identity, absent registration/authority and advice not to invest or to stop. Possible-Ponzi qualification is not reproduced; this is a limited warning overview, not a complete scheme analysis or court finding. |
| OneNews / 19056 | Needs review | Retains hypothetical poll framing and Duterte 40 percent/down from 43, but omits Robredo 33 percent, seven-point gap, rising undecided share and trend caution. Central two-person comparison is incomplete. |

All fourteen outputs pass body-fingerprint, exact-source-span, joined-text, source-order/uniqueness, nonempty-text and absolute ten-sentence-cap audits. Manual-review candidate text is retained. Summarizer calls total about 0.05 seconds per version for seven articles; this excludes retrieval/startup/review and does not establish a speed difference. No tests were added, modified or run under the user's commit-only test policy.

## What the user needs to do

Run this file on the PostgreSQL server containing the expanded source collection:

`D:/cloned repos/python-components/data/reports/summary-essential-holdout-2026-12-04/export-server-articles.sql`

This is a distinct, frozen server sample, not a replacement for the recorded local results. Seed: `2026-12-04-v523-server-1`. It excludes all historic versions plus all 71 reviewed articles (67 unique title hashes and 75 body hashes). It uses the same eligibility, general/cue sampling and review protocol. Frozen SQL SHA-256: `215dfdc55303f264228952fd6cd5de966b17c3257cec03f38be762fdf67254cb`. Exact PostgreSQL EXPLAIN planning passed locally in a read-only transaction, without ANALYZE or retrieving the server sample; the user's server permissions/schema were not separately verified.

1. Open the complete SQL file in the server's SQL editor and execute it. It is one SELECT with common table expressions (named intermediate query results), with no writes, temporary tables or required extension.
2. The result appears in the query result grid. SQL does not automatically save a file on the computer. Unlike the prior transaction-wrapped file, the final statement here is the article SELECT rather than COMMIT.
3. Export that result grid as UTF-8 CSV with column headers and complete body text. Use a name such as `summary-v523-validation.csv`. Do not export the Messages/status panel or a truncated preview.
4. Return the CSV. Up to 12 rows can appear; fewer, including no extra cue rows, is a valid availability result. Do not select replacement articles by apparent quality. Report an empty result or error if that occurs.

Then freeze/validate supplied bytes, review complete unique source bodies and record expectations before generating either summary. Compare the preserved versions without tuning. Report general and cue-selected results separately; do not aggregate targeted examples into an overall accuracy claim. If supported fresh court/safety examples are absent, state that validation is unavailable rather than calling it passed.

## Artifacts and continuation

Local ignored folder: `data/reports/summary-essential-holdout-2026-12-04/` contains plans, exact SQL, query validation, source inventory, original local CSV, exact articles, module snapshots, pre-output expectations, outputs, audits, changes and `review.html` / `review.json`. The HTML includes both versions' complete candidates (including manual) and expandable full supplied sources. These ignored artifacts do not travel with a future commit automatically; preserve the directory if moving workspaces.

All 71 articles are now reviewed evidence. Do not reuse them as unseen validation for later changes. Implementation remains V5.2.3 on `feat/media-summary-quality-research`, uncommitted; no Excel changes, DB writes, backfill, model inference, commit, push or deployment occurred.

The chat's latest logged input was 115,629 tokens, above the 100,000 warning threshold; this is a last-request proxy, not a live meter or subscription measure. Recommend a fresh chat in this local project when the server CSV returns, using this document and `docs/agent-handoffs/summary-model-continuation-2026-12-04.md`. Recommended model/effort: GPT-6.1 Sol medium for the supplied-source semantic comparison; preserve current settings unless user agrees to change. Do not create the successor chat without explicit agreement.
