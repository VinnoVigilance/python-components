# Bounded audit finding/update coverage — V5.2.7

## Decision

Keep the bounded improvement. The adaptive PCIJ audit candidate retains all six original sentences and adds two explicit later-audit updates, increasing from 274 to 318 words within the existing eight-sentence allowance. It now reports the later fund-certificate procedure and tentative warehouse repairs alongside the earlier findings. A third recognized update cannot fit, so the nonempty candidate receives `MANUAL_REVIEW` and `AUDIT_UPDATE_NOT_SELECTED`.

This is an improvement in evidence balance, not an accepted standalone summary. The approved GPT-6.2 Sol reviewer at high effort still labels this article `needs_correction`: its historical lease excerpt obscures the finding about unsupported rental payments and the distinct later rental development. The user's practical standard permits secondary omissions and rough prose; this remaining misleading relationship is material under that standard. Do not equate adding updates or a review flag with passing the quality review.

## Position in the flow and concrete gap

The flow remains article body → existing sentence ranking → bounded context expansion → verbatim candidate plus routing flags → pilot review. There is no new inference model, training stage or rewriting stage. An automatic candidate means the implemented structural checks passed; it does not mean that GPT approved its meaning.

Earlier generic audit-response boosting was rejected because responses displaced the central attributed finding about 60 contracts worth PhP2.58 billion. See `media-summary-audit-response-research-2026-12-04.md`. The gap addressed here is narrower: a selected finding can be followed elsewhere by an explicitly identified later audit update, yet the existing dependency planner did not link them.

For example, the source reports deterioration and wastage in a warehouse and later says: “Repairs at the warehouse were supposedly undertaken, COA noted in its succeeding report.” The complete update must preserve “supposedly”; selecting it must not turn a tentative repair report into verified resolution. Similarly, the later request for a Certificate of Availability of Funds (CAF) reports a procedural change, not retrospective validation of the earlier contracts.

## Implementation and supported scope

`intelligence/summary/mediaSummarizer.py` is now V5.2.7. Existing sentence scores, ranking, reserved fact priorities and budget constants are unchanged.

- Recognize explicit “subsequent”, “succeeding” or “follow-up” audit/report wording in a sentence that also names COA or uses audit/auditor wording. COA is the Commission on Audit in the observed article.
- Search only the preceding 32 sentence positions for an explicitly attributed negative audit finding. The supported observation verbs are found, flagged, noted and taken issue; negative cues include absence, without, failure, failed, inadequate, wastage and deterioration. Existing legal-definition and generic liability filters exclude recognized boilerplate. This is textual recognition, not a legal determination.
- Require a shared capitalized abbreviation other than COA, or immediate adjacency with a shared content token after removing auditor/report terms and pure numbers. Choose the nearest supported finding. A content token is an existing normalized word used by the selector; this does not establish semantic identity or resolve pronouns.
- Add the finding/update pair to the existing atomic dependency planner. Atomic means that all required sentences in the resulting dependency group must fit before any are added. A pair with neither member selected does not gain ranking priority or displace existing sentences.
- Retain adaptive target plus two context sentences, at most ten overall. Fixed-count callers retain their hard cap. Recognized omitted updates produce `AUDIT_UPDATE_NOT_SELECTED`; a recognized update without a supported link produces `AUDIT_UPDATE_LINK_UNRESOLVED`. Neither flag removes candidate text.

The observed links are the CAF finding/update, warehouse wastage/repair update and unsupported rental/subsequent agreement update in one article. The first two fit the adaptive candidate. The rental pair is not selected, and the omission is exposed. Fixed-three has no space for an update and retains its original text with the new review flag.

An acronym is an abbreviation written in capitals. Sharing one can help establish a narrow textual link, but it does not prove that two sentences discuss the same contract, entity or period. Different abbreviations, implicit replies, distant relationships, generic denials and audit updates without the explicit supported wording remain outside the mechanism. One positive article cannot establish broad generalization.

## Alternatives and trade-offs

Generic response boosts can crowd out findings and remain rejected. Raising the sentence allowance would produce longer excerpts without ensuring correct relationships. Replacing statutory or historical passages might improve this particular example, but would require a separately justified selection policy; this iteration does not infer that every such passage is expendable. A writing model could produce smoother prose but adds resource cost and another opportunity to distort incomplete evidence.

The chosen change preserves ranked findings, uses the existing context allowance and makes recognized incompleteness visible. It can still leave a misleading historical passage in a manual candidate. That limitation remains explicit rather than being presented as successful automatic summarization. No attempt was made to perfect every article or require exhaustive coverage.

## Comparison and verification

The pre-change plan, unchanged 97-article corpus and frozen V5.2.6 baseline were saved before editing. Both frozen versions were evaluated with adaptive and fixed-three settings: 388 outputs. The baseline reproduces the preceding saved evaluation exactly after normal JSON serialization of tuple/list fields.

| Case | Before → after | Meaning |
| --- | --- | --- |
| Article 33, adaptive | Six → eight sentences; 274 → 318 words; automatic → manual | Adds later CAF requests and tentative repairs; preserves every original sentence; flags omitted rental update. |
| Article 33, fixed-three | Identical three sentences and 150 words; automatic → manual | Hard cap holds; recognized update omission is visible. The central 60-contract finding remains absent. |
| Other 96 articles, each setting | Identical text, status and flags | No observed unrelated output changes. This is preservation evidence, not a fresh quality judgment. |

All four previously GPT-accepted pilot candidates are unchanged. Adaptive routing is now 77 automatic and 20 manual, compared with 78 and 19. Routing counts are not accuracy.

All 388 artifact audits pass input hashes, source-span membership, original-body membership, ordered unique selection, joined text and sentence-limit checks. A source span is the start/end location of selected text in the cleaned article; existing whitespace normalization is accounted for. Every manual candidate in this corpus retains text. The final module reproduces all 194 saved V5.2.7 results after the bounded-loop and explicit-observation refinements. Ninety-seven adaptive results match the existing worker's text, flags, status, version and synthetic task identity. Synthetic integer keys are research positions, with article IDs recorded separately; they are not database identifiers.

These are model evaluations and artifact integrity checks. No unit/integration tests were added, changed or run, following the project's commit-only test workflow. No commit was requested.

## GPT follow-up and practical assessment

The same user-approved GPT-6.2 Sol reviewer at high effort read the full unchanged source and compared both settings. It received source and candidate text without routing flags. This was a contextual follow-up using its prior pilot context, not blind or independent validation. The raw original pilot review remains unchanged.

- Adaptive: `needs_correction`, improved. The reviewer confirms that the later CAF procedure does not claim to cure old contracts and that the repair uncertainty is preserved. The historical lease excerpt still obscures the unsupported-payment finding and the separate later rental update. The omission of management's contemporaneous concurrence is now secondary, rather than a demand for perfect coverage.
- Fixed-three: `needs_correction`, unchanged. A funding rule substitutes for the central finding about actual contracts and their amount; the later procedural update is also absent. Omitting the rental topic entirely is acceptable for a short account, but the missing central finding is not.

All 12 evidence quotations match the supplied source/candidate text literally, as well as after whitespace normalization. Quote matching verifies evidence provenance, not the correctness of every judgment. Carrying forward the other fifteen adaptive pilot judgments leaves the tracking totals at four acceptable, five borderline and seven needing correction. These known development examples do not establish population accuracy.

Stop this iteration here with the incremental improvement retained. The candidate is available for review, not silently blanked or counted as accepted. General attribution and allegation/response handling remain unresolved. Do not extend these patterns simply to improve a score on the same audit article. A broader mechanism requires independent relationship examples and evidence that it preserves both findings and qualifications.

## Artifacts and boundaries

Open `data/reports/summary-audit-linked-updates-2026-12-04/review.html` for the before/after texts, GPT reasons, review flags and full source. The directory preserves the pre-change plan, unchanged inputs, both frozen modules, 388 outputs/audits, worker results, changed cases, review packet/raw result, quote checks, pilot tracking, completion checks and SHA-256 manifest. Research artifacts are ignored by Git; this document records the durable decision.

The final V5.2.7 source SHA-256 is `48bf2c8264768e9118577c9ba49ac33bf4ecbcfd0aebd89bd9a5e57d61d5913f`. The user-modified mapping workbook remains `bfb4d4743a06a02a0755d25678ded12512dba0114989fa88eb3e55e7fdfc7736`. No source-acquisition code, spreadsheet, service implementation, database record, model weights or dependency changed in this iteration. No training, deployment, commit or push occurred.

Three points to explain to a senior: preserve a finding when adding its response; an explicit later procedure is not proof that the original lapse was resolved; structural checks and GPT quality judgments answer different questions.
