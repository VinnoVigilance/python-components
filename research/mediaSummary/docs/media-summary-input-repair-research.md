# Summary input repair and capped-selection comparison

## Scope and design

On 2026-12-04 the user authorized the next bounded research package following
`media-summary-passage-selection-research.md`: address the demonstrated input
problems, compare the simple capped contract on the six reviewed articles and
the two earlier DOJ/court anchors, and retain a practical acceptance standard.
No writing stage or production Qwen integration is part of this package.

The article flow is acquisition -> configured field extraction -> stored title
and body -> independent summary and adverse-news analysis. The related-story
problem belongs at extraction while HTML structure is available. The quotation
fragment problem belongs in the shared sentence splitter. Neither calls for a
new acquisition engine or another source-specific summarizer.

## Reused extraction path

GMA's existing `BodyText` rule selected `.story_main`, including an unrelated
`story_related_content_holder` widget in the middle of the article. Its headlines
could be mistaken for part of the article's subject, such as a corruption story
inside an article about port congestion. The genuine article resumes after the
widget, so deleting the remaining plain text would destroy useful content.

The existing media spider already accepts XPath selectors and a `join_with` text
option. The join assumed that matches were elements: `string(.)` on an XPath
text-node selector returned no value in the installed selector library. The
existing join now reads string-valued matches directly and keeps element matches'
previous behavior. No helper, alternate extraction engine, or node-removal API
was introduced. This supports XPath text/attribute leaves when `output: text`
and `join_with` are supplied; it does not change the separate single/multiple
text branches without `join_with`.

GMA's configuration now selects descendant text nodes from `.story_main` outside
the verified related-story container, scripts and styles, joining the remaining
text with spaces. XPath is a query language for selecting parts of a document.
Selecting text nodes preserves nested narrative elements without assuming all
content consists of direct paragraphs. The source's container class remains in
configuration, while string-node handling is generic extraction behavior.

The configured path was inspected against two actual saved GMA pages:

- [Port congestion](https://www.gmanetwork.com/news/topstories/nation/1010730/dizon-orders-marina-lto-to-help-in-easing-port-of-manila-congestion/story/),
  source story `1010730`, reviewed record `179116`: 366 -> 337
  words, exactly the recovered body minus the verified related-story block after
  whitespace normalization. Narrative following the widget remains intact.
- [Data breaches](https://www.gmanetwork.com/news/topstories/nation/1010682/npc-11-gov-t-agencies-yet-to-fully-explain-data-breaches/story/),
  source story `1010682`, reviewed record `179125`: 252 -> 223
  words on the live page snapshot; the result matches the whole narrative with
  only the related widget removed. This second page checks the extraction rule;
  it is not an extra model-evaluation article.

Original HTML, hashes, extracted bodies and the exact removed port-story text are
preserved under the ignored research directory `input-repair/`. The rule is
demonstrated for these two layouts, not all GMA layouts. If narrative is placed
inside the related-story container in a future layout it would be excluded;
missing `.story_main` yields no body and the existing required-article-field
handling applies. Already flattened stored bodies do not regain HTML structure
automatically. No broad text-only deletion or database backfill was added.

## Sentence boundaries and version

`Usec.` and `Asec.` are added to the existing protected abbreviation expression.
For example, `both ni Usec. Markus at ni Asec. Noreen` stays within its surrounding
statement instead of creating fragments beginning with the officials' first names.
The implementation version becomes `5.2.1`, distinguishing it from prior V5.2.0
outputs. This does not change the ranking, length allowance, or selection rules.

Comparing the old and revised splitter through the existing summarizer on the
same 48 real development articles changed only record `179116`'s summary; its
status and flags remained unchanged. This is a bounded development comparison,
not evidence that every abbreviation or language is handled. The abbreviation
fix alone does not remove related headlines from previously stored text.

## Eight-article experiment

Use the six original records plus DOJ `540` and court `202803`, with the exact
single-array instruction from the earlier focused SEC revision. The schema
enforces at most eight unique sentence identifiers. Model, sampling settings,
thread count and generation budget remain unchanged. Prepared inputs reuse
`clean_text`; only the port article additionally loses the exact widget text
verified against its page HTML. The missing original CSV is not recreated.
Original-body and prepared-body fingerprints, transformations, exact prompts,
responses, timing and memory snapshots are retained. The existing V5.2 extractor
is also compared on the repaired input so gains from input quality are not
mistaken for model gains. Several things change from the original four-field
run; this is a practical pipeline comparison, not a controlled attribution of
each change's effect.

All eight requests completed, returned valid identifiers, and met the enforced
eight-passage cap. Total call time was 345.8 seconds (about 5.8 minutes). The lowest
post-request available-memory snapshot was 1.77 GiB; this does not measure peak
usage. The largest reported prompt was 3,864 tokens, below the configured
8,192-token context allowance with a 400-token generation budget. No independent
tokenization audit was performed. Token counts are not an accuracy measure.

| Record | Practical qualitative judgment | Passages / words | Seconds |
| --- | --- | --- | --- |
| NBI `32493` | Needs review: omits all three main suspects' names while keeping “above named subjects” | 5 / 178 | 25.0 |
| PTV `28651` | Usable overview: retains killed subject and distinct arrest outcome; secondary arrestees' names omitted | 5 / 156 | 20.4 |
| SEC `31076` | Usable warning-focused overview with reservations: registration, authorization and protective advice retained; explicit entity-specific Ponzi finding omitted | 8 / 335 | 42.6 |
| PCIJ `41` | Needs review: financial figures become detached from the people who own them | 8 / 277 | 87.3 |
| GMA `179200` | Usable: named defendant, acquittal, reason, relief and amount retained | 6 / 178 | 23.5 |
| GMA `179116` | Main directive usable after repair; an unattributed partial quotation remains | 7 / 180 | 22.8 |
| DOJ `540` | Usable: respondent context and different charging/dismissal recommendations retained | 8 / 243 | 22.9 |
| Court `202803` | Needs review: payer role and final-stage context insufficiently explicit | 8 / 236 | 101.3 |

These are judgments on known development cases, not an accuracy rate. Missing
secondary arrest names or detailed asset inventories does not automatically make
an overview unacceptable. The three review-required cases have material context
problems rather than merely missing peripheral detail. The SEC output is accepted
only as an overview of the warning; it is insufficient evidence for a downstream
writer to assert this entity's specific Ponzi finding. It still includes a
registration link and generic legal explanation despite instructions to avoid
them. The port output retains the main directive and complete official names,
but omits Rina Papa's attribution and the end of one quotation.

### Why stricter length is not enough

In the financial article, the model selects “The actress…” without the passage
identifying her as Escudero's wife. It later selects Trillanes's asset totals as
“The senator…” without the preceding Trillanes identity passage. Both sentences
are exact source text, but putting them after Escudero's section risks attaching
figures to the wrong person. The earlier four-field result avoided those orphan
figures. The simpler contract is therefore a regression here despite keeping the
central three-person figures.

The court extract includes the bus company as petitioner, the respondents, trial
damages of P72,000 and P10,000, and “the instant petition is DENIED.” It omits the
complaint-filing passage connecting the company with the plaintiff ordered to pay,
and the explicit affirmation of the appellate decision. The trial quotation is
not closed before the Supreme Court denial is appended. It does not explicitly
reverse the outcome, but payer and procedural-stage relationships are too implicit
for reliable standalone highlights. The earlier historical four-field result
included the party caption and appellate affirmation, at the cost of 11 passages.
The new cap is met, but its context trade-off is not acceptable for that case.

### Existing cue checks: useful warnings, insufficient certification

The saved `review.json` compares existing V5.2 fact-pattern categories between each
prepared source and extract, without introducing another checker in application
code. These patterns are text cues such as authorization, protective advice,
identification, and scheme characterization. The explicit back-reference check
also reuses the existing identification and backward-reference patterns.

They flag missing identification in the NBI case and the omitted scheme finding
in the SEC case. They also flag the omitted secondary arrestee identification in
the PTV case, which can still be acceptable for an overview. Conversely, the
financial and court results have no missing category warning, despite their
material context defects. Coverage of a category does not establish that each
person, figure or procedural stage is correctly connected. These diagnostics
could help reviewers; they cannot safely approve model outputs or choose between
V5.2 and Qwen automatically. No new automatic approval/review rule was integrated.

## Decision, limitations, and next work

Keep the demonstrated GMA extraction repair and shared abbreviation correction
in the local change set. The existing summarizer also benefits from the cleaned
port input, so removal of unrelated headlines is not a Qwen-specific gain. The
new local implementation is V5.2.1; deployment and regeneration of stored rows
have not occurred. Its summaries remain candidates, not verified facts. Existing
manual-review text retention and status/flags remain intact.

Do not replace the existing summarizer with this capped Qwen selector, add a writer,
or spend this package's remaining work on more prompt variants. The practical
benefit of valid JSON, bounded length and some good extracts does not compensate
for unresolved main identities and ownership relationships in these known cases.
There is no defensible automatic “pick the better summary” rule in this evidence.
Resource limits are relevant: a workable local batch is not evidence that another
model stage is worth its runtime or will fix the semantic failures.

The next product-oriented evaluation should review V5.2.1 on a small, separately
chosen set of new articles after the extraction changes are applied to real input.
That would evaluate the cheaper repaired baseline rather than validate this Qwen
candidate. Keep manual-review text visible and record the defects that actually
matter to readers. This is a separate next phase, not performed here. If model
research resumes instead, the demonstrated gap is preserving context dependencies
between selected passages; further surface prompt changes should not be assumed
to solve it. A writer would require its own decision and evidence checks.

Open the ignored `input-repair/review.html` under
`data/reports/summary-passage-selection-2026-12-04/` for the eight side-by-side
original-input V5.2.0, repaired-input V5.2.1 and repaired-input Qwen outputs.
`v52-input-comparison.json` additionally retains V5.2.0 on the repaired input,
separating the source-cleaning and abbreviation comparisons. Raw inputs, requests,
responses, judgments, hashes and timing remain in the same directory.

Python syntax, YAML parsing and Git whitespace checks passed. Verification used
actual article data and preserved HTML; no test suite was added, changed or run,
following the project's instruction. Excel remains byte-identical to the recovery
snapshot. No production job, database write, commit, push or deployment was run.
