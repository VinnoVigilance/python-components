# V5.2.2: bounded context selection

## Outcome

Implemented a local V5.2.2 improvement in the existing summarizer. Immediate
backward references now request their preceding usable sentence, and multi-sentence
double quotations request their complete contiguous passage. The existing length
allowance remains unchanged. This improves the demonstrated DTI references and
the new GMA quotation without adding a model or changing sentence ranking.

This is a limited context repair, not acceptance of the summarizer as reliably
complete. It does not fix missing conclusions, coverage across multiple profiles,
public-service dates or every unattributed promotional fragment. Manual-review
candidate text remains visible through the existing service behavior.

## Existing path and demonstrated gaps

Flow: extracted title/body → sentence spans and existing hybrid ranking → selected
sentences → bounded context expansion → source-span verification/status → existing
post-processing persistence. A source span is the start/end position of copied
text in the cleaned article; it establishes traceability, not completeness.

V5.2.1 already included qualification and local-context expansion. Its backward
reference check accepted any selected sentence within two indices as context.
In DTI record 1192, the introductory sentence was near “This hits a 10% average
increase”, so the actual preceding permit count was omitted. The same issue
affected the complaint-count decrease. V5.2.1 also checked unbalanced quotation
marks after selecting text, but did not attempt to complete a multi-sentence quote.

The change extends that existing post-selection path, rather than introducing a
parallel engine. No publisher name or article ID controls selection. Existing
sentence spans, sentence ranking, feature priorities, settings and service contract
are reused. `VERSION` is now `5.2.2`.

## Behavior and limits

* References recognized by the existing pronoun/back-reference patterns request
  the preceding usable sentence within the existing maximum index gap of two.
  Another nearby selected sentence is no longer treated as an adequate substitute.
  First-sentence wording such as “This report ...” still does not imply a missing
  predecessor. This is a textual heuristic, not determination of which person or
  object every pronoun refers to.
* `quotation_context` scans source sentences for paired curly or straight double
  quotation marks. A matched pair crossing sentence boundaries forms a contiguous
  group. Overlapping quote groups merge before per-sentence expansion, avoiding
  quadratic storage of nested quotation dependencies.
* The existing identification-following-event rule and qualification priority
  remain. A proposed group recursively includes its recognized dependencies before
  any new sentences are added. Qualifications and all context additions share the
  existing allowance: at most two sentences beyond the adaptive target, capped at
  ten overall. Explicit sentence-count settings retain their existing hard cap.
* If a group cannot fit, keep the ranked candidate and mark it for manual review.
  Do not partially add that group, delete a potentially material finding, truncate
  a quotation, or invent closing punctuation. A quote crossing filtered layout or
  contact sentences cannot resurrect those excluded sentences.
* `QUOTATION_CONTEXT_NOT_SELECTED` explains quotation context that cannot be
  included. `UNRESOLVED_SOURCE_QUOTATION` identifies unmatched double marks in
  selected source sentences. Existing antecedent/identification flags and final
  `UNBALANCED_QUOTE_EXCERPT` checks remain.

Unmatched source punctuation cannot establish quotation scope for the rest of the
article. A malformed nickname mark in an unselected heading therefore does not
flag unrelated later selections. Unresolved-source warnings also do not suppress
otherwise valid antecedent additions. Single quotation marks/apostrophes, speaker
attribution outside the quote, parentheses, translations and malformed source
scope are not generally resolved. Balanced punctuation is not a quality guarantee.

Adding more target sentences globally would increase irrelevant material and
still might miss the needed neighbor. Dropping every dependent sentence would
keep extracts shorter but could hide a material outcome. A writing model would
add runtime and factual risk. Retaining flagged candidates within the established
budget fits the user's practical goal while making unresolved cases reviewable.

## Real-article comparison

Evidence: ignored `data/reports/summary-context-selection-2026-12-04/`.
The directory preserves the pre-change module, inputs, plan, before/after results,
artifact audits, development-pass outputs and `review.html` / `review.json`.
The final module is also copied there as `mediaSummarizer-v522-after.py`.

The corpus contains 56 distinct records: the recovered 48 with the eight previously
prepared input versions substituted where applicable, plus the eight articles
from the separate V5.2.1 evaluation. All are now development evidence. No fresh
holdout was selected and no population accuracy estimate is justified. The plan
and all baseline outputs were saved before implementation.

Each article was processed under adaptive selection (`sentences=0`) and a fixed
three-sentence setting: 112 article/settings results in each version. The latter
is an actual-data comparison of the hard-cap behavior, not a test suite. No tests
were added, modified or run, following the project instruction.

| Setting | Results with changed text/status/flags | Changed candidate texts |
| --- | ---: | ---: |
| Adaptive, 56 articles | 8 | 4 |
| Fixed three sentences, 56 articles | 5 | 0 |

Every previously selected sentence remains selected in the final 112-result
comparison. New context changes length but does not replace existing findings in
these examples. Fixed-count outputs gain review reasons where needed, rather than
exceeding their cap. All source fingerprints, source spans, summary joins, source
ordering and applicable cap checks passed. All manual-review candidates are
nonempty. Python syntax parsing and Git whitespace checks passed.

The final 112 computations together with artifact audits took approximately
1.06 seconds locally; this includes more than the summarizer calls and is not a
production latency benchmark. No language-model inference or download was used.

### Review of changed adaptive texts

| Article | Before → after | Practical judgment |
| --- | --- | --- |
| DTI 1192 | 5 → 7 sentences; 141 → 175 words | The 40,855 permit total and 27,947 complaint total now precede their 10% changes. Usable enforcement overview; not every annual statistic is required. |
| New GMA 1011699 | 3 → 4 sentences; 111 → 122 words | Completes Duterte's quotation and bank-information explanation. Existing unbalanced-quote flag clears. Later corrected-entry/unbundling explanation is still omitted, so semantic review reservations remain. |
| GMA 179125 | 3 → 5 sentences; 109 → 148 words | Completes the Filipino quote and speaker attribution. Historical input still contains related-story widget text, and a parenthesized translation remains partial. This remains an unsatisfactory standalone result. No historical input backfill was performed. |
| Ombudsman 300126 | 4 → 5 sentences; 63 → 96 words | Completes the first selected quote. A separate five-sentence quote cannot fit; candidate remains manual review. Partial improvement only. |

The Supreme Court 202803, OneNews 212428, OneNews 219022 and PCIJ 3 candidate texts
are unchanged; their added flags explain unresolved quotation context or malformed
source punctuation. All remain manual review. The development pass initially
withheld OneNews 219022's antecedent context because of malformed source marks;
this interaction was corrected before the final comparison. A second conservative
warning approach flagged unrelated text after a malformed nickname mark; final
warnings are confined to selected unmatched marks. Intermediate outputs are kept
so those development changes are not hidden.

The separate eight-case review's other six texts are unchanged: SEC promotional
fragment, PCIJ profile balance, Ombudsman March 8 offer, and science conclusion
problems persist; UK and Treasury retain their limited-overview judgments. Do not
interpret completing the GMA quote as recovering all its material explanation.

Adaptive automatic statuses move from 49 automatic / 7 manual to 50 automatic /
6 manual solely because the new GMA quotation flag clears. These counts measure
structural status, not acceptance. In particular, known incomplete summaries can
still be automatic candidates.

## Decision and next work

Keep the bounded improvement locally. It repairs concrete context omissions
without extra model resources and retains existing selections in this comparison.
Do not integrate Qwen or a writer on this evidence, and do not claim the broader
quality problem is solved. The complete final sources and before/after candidate
texts are available in the HTML report, including every manual-review text.

The next evaluation should use a newly frozen article sample to check whether
these context additions improve reader usefulness without excessive length or
review load. The 56 known cases cannot serve as new unseen evidence. If further
development is chosen instead, distinguish conclusion/event coverage from local
context: they require different selection evidence. Adding another surface rule
does not establish general completeness. No new acquisition script, skill, agent
workflow or model stage was created.

## Workspace and continuation

Branch remains `feat/media-summary-quality-research`. This phase changes only
the summarizer implementation plus research documentation and ignored artifacts.
Existing manual-review text retention is unchanged. No database access/write,
backfill, production job, commit, push or deployment occurred in this phase.
Excel remains byte-identical to the pre-transfer snapshot, SHA-256
`bfb4d4743a06a02a0755d25678ded12512dba0114989fa88eb3e55e7fdfc7736`.

GPT-6.1 Sol at medium effort is a reasonable continuation choice for semantic
comparison and narrowly scoped selection changes; escalate for difficult shared
ranking work. This recommendation did not change any model or effort setting.
