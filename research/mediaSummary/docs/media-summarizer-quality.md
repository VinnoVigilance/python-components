# Media summarizer quality R&D

The latest local change is [V5.2.5 progress qualification](media-summary-progress-qualification-2026-12-04.md).
It reuses the existing qualification mechanism to retain explicit wording that a
condition remains high/severe despite reported improvement. On 97 known inputs,
only OneNews changes in either setting; its adaptive overview gains a material
qualification without losing the main progress statement. This is one observed
development improvement, not general response handling or production acceptance.
Acquisition fixes remain upstream-owned and require integrated verification.

The [query-5 acquisition and summary review](media-summary-acquisition-review-2026-12-04.md)
records six additional development inputs and source-owner evidence. During future
summary work, investigate acquisition/preparation defects first and report them
to the source owner; do not add source-specific summary workarounds. The review
separates confirmed UI noise and embedded-content boundaries from publisher
defects and summary coverage failures. V5.2.4 remains unchanged.

The subsequent [audit-response experiment](media-summary-audit-response-research-2026-12-04.md)
rejected two exploratory ranking changes and restored V5.2.4 exactly. Response
sentences improved in one known article, but finding/response relationships did
not improve dependably. GMA widget removal is assigned to the acquisition owner;
no summary workaround was retained. A targeted development export is prepared.

For the subsequent local 4B passage-selection comparison and its limitations,
see [the December 4 research report](media-summary-passage-selection-research.md).
The results below describe V5.2 development, not acceptance of a model replacement.
The subsequent [input-repair comparison](media-summary-input-repair-research.md)
records the V5.2.1 abbreviation change, GMA extraction repair, and eight known-case
model comparison. Earlier V5.2.0 counts and findings below remain historical.
The subsequent [eight-article baseline review](media-summary-baseline-holdout-2026-12-04.md)
and [V5.2.2 context-selection change](media-summary-context-selection-2026-12-04.md)
record the latest evidence. Local V5.2.2 completes bounded multi-sentence double
quotations and requests the preceding usable context for recognized references;
it does not establish general semantic completeness.

## Product target and integration

Produce factual highlights in the source language. Expand for material context
rather than enforcing a strict preview length. Preserve actor/action relationships,
allegation versus established finding, the latest material status reported in the
article, authorization findings, and protective advice. Multilingual capability is
desired; the reviewed rules remain English-oriented and do not establish general
multilingual support.

The existing article post-processing service calls `Summarizer` on the title and
body independently of the adverse classifier. The inspected adverse classifier
and member NER paths consume title/body, not the generated summary. This change
does not alter acquisition, classification, entity resolution, persistence, or
execution concurrency.

## Evaluation inputs and rubric

The user supplied `sample_media_record.csv` on 2026-11-30. SHA-256:
`6c015ddf90f2de26ec4042f723e8acf363bb8d357a02ea4a4dd6d0acc7db5598`.
It contains 48 distinct articles from 16 sources, three per source. There are 13
saved AUTO_CANDIDATE summaries, two MANUAL_REVIEW results without candidate text,
and 33 articles without a matching current result. All 15 saved manifests identify
V5.1.0, hybrid, sentences=0, maxInputChars=140000. The local V5.1 baseline reproduced
all 13 saved candidate texts exactly. This is a source-balanced development sample,
not a population-representative or unseen validation set.

Score source fidelity, actor/role accuracy, procedural/temporal accuracy,
critical-fact coverage, context/readability, and useful concision separately:
3 = usable and complete, 2 = minor defect, 1 = material deficiency, 0 = misleading
or unusable. Wrong-person implications, lost negation, and omissions that change
the material interpretation are failures regardless of other scores. Status counts,
word compression, and keyword coverage are not human factual-quality scores.
The current review is qualitative; no aggregate rubric score has been assigned.

## V5.2 design and supported behavior

Reuse existing cleaning, sentence spans, lexical vectors, graph rank, feature
priorities, and adaptive selection. Do not add a source-specific engine or another
NER invocation. The pre-existing incremental Counter accumulation is preserved.

1. **Qualifications:** recognize explicit dismissal recommendations and selected
   contrastive exculpatory wording as QUALIFICATION, separate from DISPOSITION.
   Prioritize that category and attempt to retain each distinct matching sentence.
   Verbatim wording preserves the difference between a recommendation and a final
   ruling. This is textual recognition, not legal-status adjudication.
2. **Local context:** recognize explicit subject-identification wording and an
   operator relationship. A selected event may bring the next usable identification
   sentence; that sentence may bring a following explicit reference such as
   "above named subjects." Selected text such as "from their possession" may bring
   its preceding usable sentence. Added context is revisited for its own local
   dependencies. Each step is limited to a gap of two source sentence indices.
3. **Bounded length:** qualifications and context share the existing allowance of
   two sentences beyond the initial adaptive target, with a total cap of ten.
   Explicit sentence-count callers retain their hard cap. Failure to fit recognized
   qualifications or identification/context adds review flags rather than silently
   certifying completeness. A first sentence beginning "This" is not automatically
   treated as having lost its antecedent.
4. **Specific information:** prefer an explicit scheme/operation/arrangement with
   characteristics of a Ponzi scheme over general definitions of investment fraud.
   Penalize recognized statutory definitions and generic advice without deleting
   them. Preserve the source's attribution and claims verbatim.
5. **Existing formatting rules:** accept AND/& and spaced/unspaced SEC advisory
   headings. Recognize additional discourse starters after terminal abbreviations,
   such as "Inc. Furthermore", so separate statements can be selected separately.

Increasing every summary's target would also retain more irrelevant text. Adding
another entity model would increase compute and dependency cost without resolving
all references. Bounded explicit rules address demonstrated cases within the
existing architecture, but are not semantic entity linking or a multilingual
coreference system. Settings/lexicons remain module-level constants like the
existing implementation; no publisher-name condition or article-ID branch is used.

## Offline development comparison

Generated baseline and candidate outputs locally on the supplied 48 bodies, with
no database connection, external API, model download, classifier call, performance
benchmark, or test-suite execution. Both versions produced 42 AUTO_CANDIDATE and six
MANUAL_REVIEW results. Seven summary texts changed; the other 41 were identical.
No article's status or flags changed. These counts do not establish accuracy.

| Record | Observed candidate behavior |
|---|---|
| DOJ 540 | Retains recommended charges and recommended dismissal for other respondents. |
| NBI 32493 | Adds subjects' names and the adjacent allegation linking them to use of company names; grows from three to five excerpts. |
| PTV 28651 | Adds the arrested persons before "their possession"; full-name coverage of the deceased and speaker is still incomplete. |
| SEC 30876 | Removes the advisory heading while retaining the named operator and substantive findings. |
| SEC 31684 | Replaces inquiry framing with the source's quantified return claim; retains registration, authorization, and warning. |
| SEC 31076 | Replaces a generic legal definition with the case-specific Ponzi-characteristics statement. |
| Supreme Court 202803 | Adds the preceding local context to a pronoun sentence; remains MANUAL_REVIEW for an unbalanced quotation. Not an accepted court synopsis. |

Local development artifacts (ignored by git) are under
`data/reports/summarizer-rd-01a22bd5/`: baseline.json, candidate.json, and review.html.
The HTML compares both summaries and includes expandable source bodies. It is a
review artifact, not a production report or reusable evaluation harness.

## Limitations and remaining work

- The 48 articles are now development data. Reserve new articles for validation.
  Proposed next corpus: 40 population-oriented articles and 20 deliberate challenge
  cases reported separately, plus an additional unseen validation set. Freeze IDs,
  exact source versions, selection seed, settings, and implementation checksum.
  Keep syndicated/duplicate stories in one partition.
- General entity-balanced selection remains unresolved (notably PCIJ 41 and 50).
  Do not replace it with hard-coded candidate names or indiscriminate name lists.
- Nearby sentences are evidence of layout proximity, not proof of identity.
  Only explicit patterns are handled. The absence of a flag is not a completeness
  guarantee. Repeated or conflicting outcomes without recognized wording can fail.
- Only one limited Ponzi-characteristics construction is recognized. It is not a
  generic evidence/outcome classifier. Generic legal text can still be substantive.
- Court decisions contain procedural history, quoted lower-court rulings and
  footnotes. News-style selection is not proven adequate for them.
- Empty titles or identities absent from the provided body cannot be repaired by
  selection. Existing HTML substring verification and language screening retain
  their prior limitations. No translation capability was added.
- Expanded excerpts can be long. Sentence caps and review flags remain conservative.
  The supplied sample does not validate every fixed-count or overflow behavior.
- Available review-candidate text is now retained by the service with its
  MANUAL_REVIEW status and manifest flags. Missing-body and no-candidate results
  still have null text. Source spans remain unpersisted; retaining that audit
  evidence would require a separate storage decision. Existing rows need
  reprocessing to receive candidate text; no database backfill has run.
- The service imports the new version automatically, but unchanged output hashes
  can retain an older saved manifest. A V5.2 implementation label does not imply
  every database row was recomputed or rewritten. No deployment or reprocess ran.
- Tests were neither added, modified nor run, following project policy. Before a
  requested commit, update relevant tests and run the appropriate checks. Then
  validate on unseen real articles before production rollout. Speed work follows
  quality acceptance and actual measurement.

## Fresh context comparison (2026-12-04)

See [the fresh eight-article findings](media-summary-context-holdout-2026-12-04.md).
V5.2.2 completes the Panay quotation but does not fix broader final-outcome and
warning-scope omissions. Assistant practical review finds three usable limited
overviews versus two for V5.2.1; this is not a population accuracy estimate.
Automatic/manual status is not factual approval. All manual candidate text remains
visible in the local side-by-side report. No tuning occurred during evaluation.

## Essential coverage improvement (V5.2.3)

See [design and development findings](media-summary-essential-coverage-2026-12-04.md).
Explicit consumption-safety and bounded operative-ruling cues reuse existing fact
selection and context expansion. Five of 64 adaptive development texts change;
GMA warning scope and FPHC final reversal are now retained. Quotation, attribution
and general conclusion gaps remain. These 64 articles are no longer unseen data;
new validation is needed. Manual-review candidate text remains available.

## Fresh local validation after V5.2.3

See [fresh local findings and server export instructions](media-summary-essential-holdout-2026-12-04.md).
Seven new general articles produce identical texts/statuses/flags between V5.2.2
and V5.2.3; no eligible new court/safety cue rows were available locally, so the
new rules remain unvalidated on fresh supported examples. Two limited overviews
are usable, four need review and one source body appears partial. New server SQL
excludes all 71 reviewed inputs and is ready for user export; do not tune on the
local sample or equate automatic routing with factual approval.

## Fresh expanded-server comparison (2026-12-04)

See [the ten-article server findings](media-summary-essential-server-holdout-2026-12-04.md).
All V5.2.2/V5.2.3 texts/statuses/flags are unchanged. General cohort: four usable
limited overviews and four needing review; additional court cohort: both need
review. No consumption-safety examples. All three court formats escape ruling
recognition; two remain automatic with material omissions. An alleged error also
loses its attribution. Twenty integrity audits pass, illustrating that exact
copying does not establish semantic completeness. Manual candidate text is visible.
The earlier server export request is fulfilled; all 81 reviewed inputs are now
known evidence. No tuning occurred. Next is bounded design for final-order and
attribution coverage using existing selection/context paths, then fresh validation.

## Bounded ruling and attribution development (V5.2.4)

See [design, results and fresh-export instructions](media-summary-ruling-attribution-2026-12-04.md).
The existing selector now recognizes the observed final-order variants and flags
selected explicit error lists without their attribution context. On all 81 known
inputs, three texts change and 78 result records remain unchanged in each of
adaptive and fixed-three settings. All three latest court orders are recovered;
adaptive Azores is now manual for its detached allegation. Stellar quotation and
Lopez broader remedy gaps remain. All 324 integrity audits pass; no tests ran.
This is development evidence. New SQL excludes all 81 inputs for fresh server
validation; no deployment or stored-record reprocessing has occurred.

## Fresh V5.2.4 server review (2026-12-04)

See [the fresh ten-article findings](media-summary-ruling-attribution-holdout-2026-12-04.md).
One result changes: Valmonte gains its final reversal and reinstatement, with a new
quotation-context flag and manual routing. Nine records are unchanged. Pantranco
already contains its modified order in V5.2.3; neither court overview is accepted
as a whole. General articles: two clear limited overviews, one borderline primary-
target overview, five needing review. No consumption-safety or explicit error-list
validation. All 20 integrity audits pass and manual text remains visible. No tuning
occurred. The query request is fulfilled; all 91 reviewed inputs are now known
evidence. Broader response/context omissions and page-widget contamination remain.

## Final known-input assessment with source fixes assumed (2026-12-04)

See [the clean-input assessment and practical decision](media-summary-clean-input-final-assessment-2026-12-04.md).
Frozen V5.2.5 runs on 97 known articles under original, verified-cleanup and
additional assumed court-control removal conditions, plus two separate social-
embed sensitivity cases. All 293 artifact checks and 194 summary-worker
comparisons pass; all 18 manual candidates in the combined assumed-fix corpus
retain text. These checks establish output integrity, not meaning completeness.
The detailed 16-article assistant review finds six useful limited overviews,
two borderline and eight needing review, including four automatic candidates.
This is a difficult development sample, not fresh population validation.
Freeze for a bounded assisted staging pilot with human review of every candidate;
do not enable unattended reliance. No deployment, further tuning or training is
required to inspect these results. Original inputs, source evidence, assumptions
and actual candidate text are preserved in the linked local review artifacts.

## User-approved GPT pilot labeling (2026-12-04)

See [the blind GPT review and evidence](media-summary-gpt-pilot-review-2026-12-04.md).
A separate GPT-6.2 Sol reviewer at high effort read all 16 full supplied articles,
with prior labels and routing hidden. It labels four acceptable, four borderline
and eight needing correction; five automatic candidates need correction. All 84
evidence quotations match the supplied packets. Seven labels differ from the
earlier assistant review, including a stricter assessment of the jail-congestion
candidate's selected rule scope. GPT labeling replaces human labeling for this
one-off pilot as requested; results are recorded as GPT-reviewed. The data remains
known development evidence, and quote matching does not certify the judgments.
No production review gate, summarizer change or deployment occurred.

## Bounded context improvement (V5.2.6)

See [the design, budget comparison and GPT follow-up](media-summary-bounded-context-2026-12-04.md).
The existing final-order recognizer now accepts explicit active Court actions;
the existing dependency planner groups an observed adjacent eligibility rule,
additional allowance and referential restriction. Budgets are unchanged. One
adaptive court candidate recovers its final outcome and shrinks from 437 to 310
words; GPT's contextual follow-up moves it from correction to borderline. One
unchanged jail candidate gains an eligibility-context review flag when the linked
group cannot fit. The other 95 adaptive and 96 fixed-three candidate tuples remain
unchanged, including all four accepted pilot candidates. All 388 artifact checks,
97 worker comparisons and 19 follow-up quotation checks pass. These are known
development cases, not fresh validation. Keep the bounded improvement; no claim
of complete legal reasoning, general response handling or automatic readiness.

## Linked later-audit updates (V5.2.7)

See [the bounded design, comparison and GPT assessment](media-summary-audit-linked-updates-2026-12-04.md).
The existing dependency planner now links explicitly worded later audit updates
to supported preceding findings, using the existing context allowance and no
ranking boosts or replacement. The adaptive PCIJ audit candidate retains every
original sentence and adds the CAF procedure and tentative warehouse repairs:
274 → 318 words. The omitted rental update triggers manual review with text
retained; fixed-three keeps its text and gains the same omission flag. The other
96 articles in each setting and all four accepted pilot candidates are unchanged.
All 388 artifact audits, 97 worker comparisons and 12 GPT evidence quotations
pass. GPT's contextual follow-up calls the adaptive candidate improved but still
needing correction because the historical lease excerpt obscures the rental
finding/update. The pilot tracking totals remain four acceptable, five borderline
and seven needing correction. Keep the bounded improvement, without claiming
general audit-response understanding or fresh validation from this one positive
known article. No training, test-suite execution or deployment occurred.

## Architecture comparison with V5.2.7 frozen

See [the direct-writing comparison and bounded two-stage follow-up](media-summary-direct-model-comparison-2026-12-04.md).
Further V5 sentence-selection patches are paused. Direct Qwen3.5:4B writing was
compared with the unchanged V5.2.7 on eight fixed known articles, using complete
prepared bodies and one generic prompt. Contextual GPT-6.2 Sol high review, with
method identities hidden, found three acceptable and five correction cases for
each method. Direct writing recovered the tribunal explanation but regressed on
the investment warning and introduced actor, attribution and chronology errors.
It does not meet the replacement criterion. All 88 reviewer evidence quotations
matched their saved source/candidate text. Direct generation took 13.6 minutes;
this is development evidence, not an unseen success-rate estimate.

A single bounded evidence-then-writing follow-up covers two known failures,
without article-specific retries. Its detailed status and final resource snapshot
are recorded in the comparison document. Research artifacts retain every summary,
including manual-review text and its routing tag. The new lookup-driven fresh
sample SQL excludes the known corpus; the user should run it only after local
inference ends and the model is unloaded. No training, deployment, Excel edits or
test-suite execution is part of this comparison.

## Different model family and query-6 intake

See [the fresh-export intake and Phi-4-mini comparison](media-summary-fresh-query6-and-phi4-comparison-2026-12-04.md).
Query 6 supplies eight new articles, preserved unchanged. GMA's embedded related
headlines and PCIJ's trailing site widget remain acquisition-owner issues; the
5,015-word interview article needs explicit context assessment. Query categories
are discovery cues, not verified article labels.

A genuinely different model, Phi-4-mini, was downloaded and compared on four
fixed known cases using the exact prior Qwen task prompts and generation options.
It produced one acceptable control and three correction cases under contextual
GPT-6.2 Sol high review; all 37 new evidence quotations matched. Earlier/final
court awards, audit periods and actor roles remain material failure points.
Generation took 5.2 minutes. A memory-guard stop was preserved; after the user
freed RAM, the last two requests unloaded between articles. The final model list
is empty and the RAM snapshot is 8.09 GiB available.

Phi fails the predeclared advancement screen, so no fresh-model generation or
further prompt tuning occurred. Equal known-case counts do not prove V5.2.7 is
the best approach. Keep it frozen as a fallback; determine the deployment budget
and hosted-writer constraints before selecting a stronger candidate. All manual
review candidate texts remain available. No production integration, source
repair, Excel edits, test-suite execution or commit is included.

## Resource decision and V5.2.7 fresh assessment (2026-12-05)

The user chose to keep V5.2.7 within existing resources and stop further model
experiments. This supersedes stronger/hosted-model investigation as the immediate
next action. See [the eight-article fresh assessment](media-summary-v527-fresh-query6-assessment-2026-12-05.md).

Frozen V5.2.7 generated all eight nonempty candidates in 0.1543 seconds, with
full manual-review text and no original-source cleanup. Contextual GPT-6.2 Sol
high judged two acceptable, two borderline and four needing correction. Two
of six AUTO_CANDIDATE outputs need correction; two more are borderline. These
small selected-case counts do not estimate population accuracy. All 49 review
quotations and all selected sentence spans matched their saved evidence.

Keep this as a source-linked draft implementation, not automatic factual approval.
No production GPT gate, rule patches, model inference, training, database writes,
Excel edits, tests or deployment occurred. Full candidate texts, source bodies,
routing and semantic judgments are in the linked report's HTML artifact.
