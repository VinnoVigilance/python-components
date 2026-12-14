# V5.2.5 final local assessment with source fixes assumed

Follow-up: the user selected GPT labeling in place of human labeling for the
pilot. See [the separate blind GPT-6.2 Sol high-effort review](media-summary-gpt-pilot-review-2026-12-04.md):
four acceptable, four borderline and eight needing correction. The human-review
recommendation and earlier assistant labels below are preserved as historical
assessment; the follow-up records the current reviewer choice and disagreements.
No production GPT gate has been installed.

## Decision

Freeze V5.2.5 as a candidate for an **assisted staging pilot**: a person reads the candidate alongside the source before relying on it. It is not ready to replace source reading automatically across these sources. This is a practical decision, allowing secondary omissions and awkward wording; the remaining failures concern central meaning, not a requirement for perfect summaries.

The requested local assessment is complete. No further server export, training, model download or user action is needed to inspect it. No staging execution or deployment has been performed. The next operational step, if this limited use is acceptable, is a bounded staging pilot with source fixes integrated and human review of **every** candidate, including automatic candidates. Do not treat absence of a manual flag as approval.

This assessment does not assert that owners' source fixes are deployed, or that every available input is clean. It tests evidence-backed local repairs and explicitly identified assumptions. All 97 articles were previously seen during development; this is a final assessment of known behavior, not independent validation or a production accuracy estimate.

## Where this fits in the product

The flow is source page/API → acquisition and text preparation → article body → V5.2.5 sentence selection → candidate text, status and flags → post-processing storage → consuming application/reviewer. Acquisition means collecting the article; preparation converts its HTML structure into text. Sentence selection chooses existing source sentences instead of generating new prose.

V5.2.5 is a rule-based extractive summarizer. It has no learned parameters to train. We froze its implementation and used the production-like settings `engine="hybrid"`, `sentences=0` (adaptive length), and `max_input_chars=140000`. No Qwen/Ollama invocation or additional RAM was needed. Further training would require a different learned component and a separate evaluation design.

An `AUTO_CANDIDATE` has passed the summarizer's implemented checks; it is not a factual-completeness certification. A `MANUAL_REVIEW` carries detected risks, such as a selected quotation lacking context. Both retain candidate text. The existing service retains text for both statuses; the assessment exercises the existing summary-only worker, without database calls. It does not verify a frontend badge, persistence, parallel process orchestration or deployment.

## Input preparation and boundaries

Original bodies and previous outputs are preserved. Cleanup uses saved page/API evidence and records hashes, selectors, removed content and before/after fingerprints. A fingerprint is a SHA-256 digest used to identify the exact bytes reviewed.

| Input | Local treatment | Evidence and limitation |
| --- | --- | --- |
| GMA 179124, credentials | Remove only the `story_related_content_holder` widget | Saved page's original container matches the supplied body after whitespace normalization. Genuine paragraphs after the widget remain. 205 → 174 words. |
| GMA 179125, breach reports | Same verified widget exclusion | 252 → 223 words. Agency response, deadline and violation wording remain in the input; the summarizer can still omit them. |
| GMA 179116, port congestion | No new edit | The 97-article corpus already contains its earlier verified widget-free copy, 337 words. It is not counted as another repair. |
| PCIJ 32 | Remove the Like and Related controls only | Saved `.entry-content` matches the supplied article. 2462 → 2457 words. The publisher's incomplete sentence remains; missing words cannot be reconstructed. |
| Court 211419 | Remove only the printer-friendly link | Saved `#left .single_content` matches the supplied body. Headings, earlier decisions, final order and footnotes remain. |
| Nine other court records | Additional assumed-fix scenario: remove the exact leading `View printer friendly version ` label | Its UI function is verified on 211419; these nine individual DOMs were not independently checked. No other court text is removed. |
| Interaksyon 309176 and 309191 | Primary copies retain tweets. A separate sensitivity scenario removes only `blockquote.twitter-tweet` blocks | Existing HTML-to-text conversion reproduces supplied bodies. Tweet text, author/date, HTML and links are preserved in a sidecar. Narrative-only treatment is a policy assumption, not a verified owner fix. Ordinary quotations, photo captions and publisher-authored repeated text remain. |

The additional nine court inputs are 202803, 193360, 207077, 211386, 211416, 211433, 211409, 211420 and 211431. This gives 13 modified bodies in the combined assumed-fix corpus: four saved-page-verified removals and nine exact-label assumptions. Other bodies remain as supplied, including previously documented preparation. No generic deletion of adverse statements, denials, quotations, captions, headings or document endings was introduced.

Live OneNews and Ombudsman requests were blocked in the prior acquisition review; their supplied bodies were used unchanged. No missing publisher text or inconsistent numerical statement was silently corrected. These limitations prevent calling this a fully verified clean production dataset.

## Evaluation and technical outcome

There are three 97-article settings: original, conservative saved-page cleanup, and that cleanup plus assumed removal of the nine identical court controls. Two additional Interaksyon sensitivity results bring the total to **293 summary outputs**. These are repeated conditions on 97 articles, not 293 independent articles.

- All 97 original results reproduce the frozen V5.2.5 baseline exactly, including diagnostic fields.
- Conservative cleanup changes text/status/flags for GMA 179124, GMA 179125 and court 211419. PCIJ's footer removal does not change its candidate because existing summarizer cleaning already handles it. The other 94 candidate tuples are unchanged.
- Removing the nine additional court controls changes all nine candidates. Twelve candidates therefore differ from the original in the combined assumed-fix corpus. All routing statuses and flag lists remain unchanged.
- Combined assumed-fix routing is **79 automatic candidates and 18 manual-review candidates**. All 18 manual candidates retain nonempty text. These are routing counts, not quality scores.
- Every output passes input-fingerprint, whitespace-normalized source-span, ordered unique selection, joined-text and adaptive sentence-cap checks. A source span is the start/end location of selected text in the cleaned article; whitespace normalization accounts for existing multiline bullet handling.
- All 97 conservative and all 97 combined assumed-fix candidates match the existing worker's text/status/flags/version and synthetic task identity: **194 worker comparisons**. Synthetic local keys are mapped explicitly to corpus IDs, including nonnumeric research IDs. These checks do not claim database identity or persistence validation.

These are model evaluations and research artifact checks authorized by the request to test the model. No unit/integration test suite was added, changed or run. The summarizer and Excel workbook hashes remain unchanged.

## Practical review of meaning

The predefined detailed sample is the latest ten query-3 articles plus six query-5 articles, **16 known articles**. Original source expectations from their earlier reviews are reused and candidates are reassessed under the cleanup scenarios. Court 211419 review covers opening/issues, selected context and final order, not its complete 14,665-word merits. Other changed court outputs were inspected for selection changes, without claiming a fresh full-source legal review. GMA 179125 is an additional changed-case review outside the 16-article count.

An assistant review finds **6 clear useful limited overviews, 2 borderline overviews and 8 needing review** in the detailed 16. Of the 12 automatically routed candidates in this sample, four still need review for material coverage. These are descriptive counts from a deliberately difficult development sample, not a success rate for the source population. Two PCIJ articles concern the same election series and are not independent story examples.

| ID / source | Practical judgment | Reason |
| --- | --- | --- |
| 633 / DOJ | Useful limited overview | Ranking, its meaning and recognized efforts survive. Seventh consecutive year is secondary. |
| 300829 / PTV | Useful limited overview | Inauguration, location and access-to-justice purpose survive. Merged bullet wording is awkward but understandable. |
| 179124 / GMA | Useful limited overview after cleanup | Credentials event, ambassador, place and date survive; unrelated missile headlines disappear. Not every bilateral detail is required. |
| 309176 / Interaksyon | Useful limited overview | Main resignation request and historical context survive. The narrative-only sensitivity changes the historical examples without providing every later outcome. |
| 300159 / Ombudsman | Useful limited overview | Awards event, categories, date and committee survive. One arbitrary recipient fragment is rough; all ten names are not required for an event overview. |
| 222484 / OneNews | Useful limited overview | Attributed improvement, court measures and COA's continuing-severity qualification survive. Proposed BJMP program is secondary for this overview. Source figures remain uncorrected. |
| 237353 / US Treasury | Borderline, primary-target scope | Main Xinbi action and coordinated seizure survive. Supporting entities are unnamed and generic compliance text consumes space. Not a complete target/entity summary. |
| 32 / PCIJ | Borderline, procurement scope | Project-management criticism, costs, Abas's peripherals explanation and pending forensic examination survive. Jimenez's replacement/no-compromise response is omitted. The candidate does contain an official response; saying all response was lost would be inaccurate. |
| 222430 / OneNews | Needs review | Timing/motive defense and an unexplained police-operation allegation survive, but the specific attributed allegation linking Albayalde to the 2013 raid is inadequately introduced. |
| 300653 / UK government | Needs review | Generic opportunity/risk/cooperation language replaces all three concrete priorities and initiatives, including the Maritime Cyber Code. |
| 33 / PCIJ | Needs review | COA's main CAF finding survives, but Comelec's relevant response/later CAF request and lease update are omitted. Footer cleanup cannot fix selection relationships. |
| 300023 / Panay | Needs review; manual text retained | The income threshold has a detached reference and broken quotation. The main cityhood aspiration survives, but its explanation is not coherent enough. |
| 211420 / court | Needs review; manual text retained | Final modified service-period order survives, alongside the contrary earlier 1956 computation and broken quoted memorandum. Earlier and final outcomes are easy to confuse. |
| 211431 / court | Needs review; manual text retained | Final reversal survives. Assumed control removal additionally recovers a case-specific service rule, but procedural detail and an unrelated precedent fragment remain; no clear complete explanation of invalid service. |
| 309191 / Interaksyon | Needs review in both scenarios | Removing tweets replaces a tweet excerpt with a ballot-threshold sentence. The central explanation of PET authority is still omitted. |
| 211419 / court | Needs review; manual text retained | Removing the printer control preserves party identity but does not recover the final petition denial, affirmance and reprimand. Selected forum-shopping discussion must not be mistaken for the final operative order. |

Additional changed GMA 179125 is borderline: the main 11-agency reporting failure and the two reporting agencies survive, while a partly selected bilingual quotation/translation reads awkwardly and the reporting deadline is omitted. Removing the widget does not itself produce a polished standalone account. It remains automatic with no flags.

## Why cleanup is not enough, and what to finalize

For example, the original credentials candidate copied unrelated North Korean missile headlines because those headlines were inside the collected article container. Removing that verified widget fixes the input and yields a useful event overview. In the recount article, the explanation of PET authority is already present in the clean narrative; the selector chooses introductory and ballot-threshold material instead. That is a selection problem even if acquisition is fixed perfectly.

The lightweight extractive design avoids an extra inference model and preserves source wording. Its trade-off is weak handling of long-distance relationships: allegation and denial, audit and response, earlier and final ruling, and a speech's purpose versus generic introductory language. Copying true source sentences can still create an incomplete or misleading overview.

Finalize the current version and assessment artifacts for an assisted pilot rather than continue adding rules against these same examples. A human-review workflow is immediately usable but costs reviewer time. Unattended use is cheaper operationally but leaves demonstrated unflagged failures. A later evidence-selection-plus-writing model may improve coherence, but it adds memory/runtime requirements and cannot restore a material fact absent from its selected evidence; it needs separate resource and meaning evaluation.

No additional tuning or training is required to begin the limited pilot. Before enabling automatic reliance, integrate the real owner fixes and review new articles not used in development, including long legal rulings and finding/response stories. That is an independent acceptance gate, not a reason to block the completed local risk assessment or ask for another export now. A pilot should preserve original text, model version, settings, candidates, flags and reviewer decisions, so improvement can be measured without changing the comparison midway.

Three points to explain to a senior: source cleanup and summary selection solve different problems; automatic routing is not semantic approval; V5.2.5 is a resource-light review aid with known limits, not yet a dependable automatic substitute for the article.

## Review artifacts

Open `data/reports/summary-clean-input-final-assessment-2026-12-04/review.html` for the candidates, manual tags, before/after comparisons, sensitivity outputs and original/assumed-fixed bodies. The directory also contains pre-generation plans, frozen implementation, all inputs, outputs, cleanup provenance, social sidecar, worker comparisons, qualitative judgments, checks and SHA-256 manifest. Research artifacts are ignored by Git; this document records the durable decision. Existing previous reports remain historical evidence.

The model file SHA-256 remains `aa8f7338f8156d0a272c8392dfe706748793dbfedc04df739d6a945880bb08ac`. The user-modified mapping workbook remains `bfb4d4743a06a02a0755d25678ded12512dba0114989fa88eb3e55e7fdfc7736`. No production acquisition/preparation or summarizer code was edited in this assessment; no database, Excel file or original export was written. No commit, push or deployment occurred.
