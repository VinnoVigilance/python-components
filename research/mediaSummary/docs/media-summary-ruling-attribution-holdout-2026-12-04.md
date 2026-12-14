# Fresh server review of V5.2.3 and V5.2.4

Completed on 2026-12-04 using the user’s `C:/Users/admin/Desktop/query 3 .csv`. No summarizer changes were made during this evaluation.

## Outcome

One of ten text/status/flag results changes: Valmonte gains its final reversal and reinstatement of trial-court orders. The other court article and all eight general articles are unchanged. This provides narrow fresh evidence for the added `decision` action subject; it does not establish broadly acceptable court summaries or general completeness.

| Cohort | Fresh articles | Practical assistant assessment, both versions |
| --- | ---: | --- |
| General | 8 | Two clearly usable limited overviews, one borderline primary-target overview, five need review |
| Additional court cue | 2 | Both need review overall; one final order recovered by V5.2.4 |
| Consumption-safety cue | 0 | No evidence supplied |

Practical review permits secondary omissions and minor editorial roughness. “Needs review” includes material context/response omissions and page contamination; it does not mean every excerpt is false. The borderline Treasury case contains a useful core event but omits other designated entities. These are assistant judgments, not independent human labels or population accuracy. The samples differ from earlier rounds, so their usability counts cannot measure a trend in overall quality.

## Article findings

| ID / source | Assessment | What matters |
| --- | --- | --- |
| 211420 Supreme Court, Pantranco | Needs review, unchanged | Final modified service-period order is present in both versions, but an earlier 1956 computation remains without clear attribution, alongside broken memorandum quotation and weak identification/reasoning. |
| 211431 Supreme Court, Valmonte | Improved but needs review | V5.2.4 adds reversal of the Court of Appeals and reinstatement of trial-court orders. Procedural/address detail and an unrelated precedent fragment remain; no clear case-specific explanation of invalid service. |
| 633 DOJ | Usable limited overview | Tier 1 result, report year, meaning of meeting minimum standards and several recognized efforts survive. Seventh consecutive year is secondary here. |
| 222430 OneNews | Needs review | Timing/motive dispute and Albayalde’s report of dismissed earlier charges survive, but the selected “police operation” lacks its raid context and the specific attributed allegation. |
| 300653 UK government | Needs review | Broad benefits, risks and cooperation stance survive; all concrete initiatives and the three priorities disappear, leaving a generic position statement. |
| 33 PCIJ | Needs review | COA’s 60-contract/Php2.58-billion CAF finding survives, but Comelec’s explanation and later CAF-request compliance do not. An old warehouse agreement appears without renewal context. |
| 300829 PTV | Usable limited overview | Marcos’s Sulu Hall of Justice inauguration and access-to-justice purpose survive. A merged bullet-list sentence is awkward but does not reverse the main event. |
| 300023 Panay | Needs review | Cityhood remains an aspiration, but the quotation is unbalanced and “it has been raised to P100 million” lacks the preceding income yardstick. |
| 179124 GMA | Needs review | Credential event/name/date survive, but an Other Stories missile-news widget is selected with a bilateral-meeting sentence. This is source-page contamination plus selection/cleaning failure. |
| 237353 US Treasury | Borderline primary-target overview | First three sentences explain the Xinbi sanctions and coordinated DOJ seizure. SafeW Technology and Anwen are unnamed; half the selection is generic compliance/whistleblower material. Useful for the primary target only, incomplete as an overview of all designations. |

All full supplied bodies were read before generation and source expectations were recorded. No obvious partial body was identified; GMA includes a page widget. Sources are assessed as supplied, not independently verified current facts, laws or sanctions guidance.

## Court recognition and routing

Pantranco’s order is recognized by both modules: V5.2.3 can match the nearby `Case ... is AFFIRMED` wording despite lacking `decision` as a subject. It would be incorrect to credit its existing final sentence to V5.2.4.

Valmonte’s `WHEREFORE, the decision appealed from is REVERSED ...` is unrecognized and unselected in V5.2.3, recognized and selected in V5.2.4. The new final-order sentence replaces a sentence describing the petitioners’ specific service objections. Thus this is a useful outcome-for-background trade-off, not lossless expansion.

The final sentence intersects the quotation parser’s interval 92–104, a 13-sentence group that exceeds the budget. It therefore introduces `QUOTATION_CONTEXT_NOT_SELECTED` and routes Valmonte from automatic to manual. This conservative structural flag does not establish that the final order is itself a quotation. Quote punctuation can span legal discussion and footnotes; the parser does not resolve semantic quotation boundaries.

V5.2.3 routes eight automatic/two manual; V5.2.4 seven automatic/three manual. General stays seven automatic/one manual, while the additional court cohort changes from one automatic/one manual to both manual. Every manual result retains nonempty candidate text. Automatic status remains absence of implemented flags, not factual approval.

No explicitly attributed error-list group is recognized in either new court body, and the new unrecognized-order fallback flag does not fire. This sample therefore supplies no fresh positive validation of those paths, or of the newly added IN VIEW opening/colon closure. Consumption-safety validation is also absent.

## Evidence and integrity

Ignored artifacts: `data/reports/summary-ruling-attribution-holdout-2026-12-04/`.

Open `review.html` for all ten side-by-side candidate pairs with statuses, flags, review notes and expandable supplied sources. `review.json` contains decisions. `outputs.json`, `recognition.json`, `artifact-audits.json` and manifests preserve the exact results, recognition diagnostics and checks. Original CSV, SQL, validation plan and frozen modules are retained. The source-expectation fingerprint is recorded in the run manifest.

- Original CSV: 77,775 bytes; SHA-256 `535be7a1b6df6a22cda7fc02f8b24ffc957a5c61d5045acf93e52ace1aa5c806`.
- Frozen V5.2.3 SHA-256: `cfc6f9a270c721a251d534790e1421f5295a96eea9ddd140c1551b10d041f79a`.
- Frozen V5.2.4 SHA-256: `64c5b01f686883e69f8469e912baaea9f39d58198aee6ea0e459e70b91da9195`.
- SQL SHA-256: `4936b78a88dd90b93e15c2edc4d99340cbf9d6c0d55e36962628540ac29e9ba1`.
- Seed: `2026-12-04-v524-server-1`.
- Settings: hybrid engine, adaptive sentence count, 140000 input characters; Python 3.11.9 in vv-env.

Every row passes supplied seed, word count, normalized-body fingerprint, eligibility, cohort and prior exact-title/body exclusion checks. All ten identities/bodies are unique, with eight distinct general sources. All publishers were previously represented. Five-word shingle overlap at Jaccard >=0.15 found no matches against the 81 known bodies. Exact novelty and this overlap screen do not prove semantic independence. The full server candidate pool/inventory was not supplied, so global seeded ranking cannot be independently reproduced.

All 20 output audits pass: matching body fingerprint, exact selected spans, correctly joined output, ordered unique selection, absolute ten-sentence limit and nonempty candidates. Byte-level integrity does not prove that the excerpt preserves the article’s meaning. Ten calls took approximately 0.595 seconds for V5.2.3 and 0.471 seconds for V5.2.4 in a single local run including initial setup; this is not evidence that the new version is faster.

No tuning, source replacements, external fetching, model inference, tests, Excel writes, database writes, commit, push, deployment or stored-record reprocessing occurred. The current summarizer stays V5.2.4.

## Next development decision

All 91 reviewed inputs are now known evidence. Do not repeatedly tune and re-evaluate them while calling them fresh validation. No further server export is needed to finish this review.

The result supports keeping the bounded court-recognition improvement locally, but does not support production acceptance. Further final-order regex additions alone will not solve the observed general-news failures. Before the next change, prioritize a single demonstrated gap in existing paths: separate embedded page widgets from narrative, or preserve material response/final qualifications rather than legal boilerplate. GMA provides a concrete page-contamination example; PCIJ provides a concrete response/chronology example. Inspect existing ingestion and clean-text behavior before choosing where a reusable capability belongs. No implementation for either gap was added in this evaluation.

Any future quality judgment should separately report clear usefulness, restricted-scope usefulness, semantic failure and input contamination. This avoids treating every secondary omission as a failure while still exposing material errors. A writing model remains premature while evidence selection is incomplete. GPT-6.1 Sol medium remains a reasonable recommendation for the next scoped design/review; no model setting was changed. The user explicitly chose to continue in the same chat and declined a fresh-chat summary.
