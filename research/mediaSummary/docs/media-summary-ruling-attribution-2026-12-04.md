# V5.2.4: final orders and explicitly attributed error lists

Completed local development on 2026-12-04. This follows the ten-article server review. The goal is a useful, resource-conscious overview: material final outcomes and attribution matter; preserving every secondary detail is not required.

## Design and pipeline fit

The existing path is media record → Content.Title/BodyText → summary worker → Summarizer selection/context expansion → summary text/status and processor flags. The service keeps source_name in its prediction manifest; it does not pass document type or publisher metadata to the summary worker. Both direct and spawned-worker execution use the same summarizer.

This change stays in `intelligence/summary/mediaSummarizer.py`, now version 5.2.4. No source-specific acquisition path, database schema, worker contract, model or external dependency is added. Publisher names and article identities do not determine behavior. Existing context expansion means that when selected sentences depend on other source sentences, the selector adds them together if the sentence allowance permits; otherwise it retains the candidate and requests review. This remains an extractive system: it selects existing sentences rather than writing new ones.

The concrete gaps were unsupported final-order wording and a list of alleged errors presented without its introduction. The implementation:

1. Extends concluding openings to `IN VIEW OF THE FOREGOING`, adds `decision` to the action subjects, and supports a `SO ORDERED:` continuation as well as a standalone period/exclamation closure. The existing completed-action requirement, four-following-sentence bound, last-complete-block preference, multiple-block warning and outcome-first selection remain.
2. Adds `OPERATIVE_RULING_UNRECOGNIZED` when an opening with a recognized completed action or a formal closing is visible but no supported group exists. A later unmatched opening/action after a recognized block also requests review. A generic “Accordingly” transition alone is insufficient.
3. Detects an explicit allegation/argument introduction ending in “following errors”, “errors assigned” or “assignment(s) of error”, followed by a colon and optional first number. It looks up to 32 following sentences for an explicit rebuttal that the party’s contention/argument lacks merit. The intervening list is a context group. Selected items require the whole group; missing budget or filtered fragments produce `ALLEGATION_CONTEXT_NOT_SELECTED`. An introduction without a recognized end produces `ALLEGATION_SCOPE_UNRESOLVED` for selected sentences in the bounded possible scope.

An operative ruling is the court’s final order. It differs from an earlier award, a party’s request or a quoted lower-court decision. In Lopez, the desired selection includes the final affirmed-with-modification order and the full-backwage income deduction, rather than relying on an earlier reinstatement award. In Azores, “The SEC sanctioned ... a violation ...” belongs to the petitioner’s allegations; selecting those exact words without their framing does not make them a court finding.

Why this design: it composes existing scoring, fact reservation and context budgets rather than creating a second summarizer. A writing model could improve prose but adds resource cost and another opportunity to distort an already incomplete evidence selection. Routing every court document to manual review is a simpler conservative alternative, but needs dependable document typing and increases review load. Adding publisher-specific rules would hide the structural problem and scale poorly.

## Development evidence

Frozen baseline V5.2.3 and final V5.2.4 snapshots, all 81 known bodies, settings, outputs and audits are in ignored `data/reports/summary-ruling-attribution-2026-12-04/`. Open `review.html` for all 81 article pairs under adaptive and fixed-three selection, with manual status, flags and full supplied bodies. Changed cases appear first. `review.json` records review notes; `changes.json` enumerates differences. The earlier evaluation artifacts remain unchanged.

Both settings use `engine=hybrid`, `max_input_chars=140000`. Adaptive means the existing word-count rule chooses a sentence target, with up to two context sentences and absolute cap ten. Fixed-three means a hard maximum of three selected sentences. No claim is made that three long source sentences are short in words.

| Setting | Known inputs | Changed texts | Unchanged text/status/flag records |
| --- | ---: | ---: | ---: |
| Adaptive | 81 | 3 | 78 |
| Fixed-three | 81 | 3 | 78 |

Only Stellar 211416, Lopez 211433 and Azores 211409 change. Their final orders are recovered in both settings. Adaptive Azores changes from automatic to manual because its detached alleged error remains. Fixed-three Azores does not select that alleged error and stays automatic. Adaptive Stellar remains manual for quotation problems; fixed-three Stellar newly receives antecedent/quotation flags. Lopez remains automatic, but that is not approval of completeness.

The first development pass also flagged SEC advisory Extreme Hataw 1100 because it used “Accordingly” before a general conditional warning. That false alarm led to tightening the fallback condition to require a recognized action or formal closing. First-pass artifacts are preserved. In the final comparison this advisory is unchanged. This is development adjustment on known examples, not independent validation.

All 324 output-integrity audits pass: source fingerprints, exact spans, joined output, sorted unique selection, sentence caps and nonempty manual candidates. Python syntax parsing and Git whitespace checks pass. These checks do not prove semantic accuracy. No tests were added, modified or run, following project policy. No Excel writes, database writes, inference, downloads, commit, push, deployment or stored-record reprocessing occurred.

Final V5.2.4 SHA-256: `64c5b01f686883e69f8469e912baaea9f39d58198aee6ea0e459e70b91da9195`.

## Remaining limits

- Stellar still has unbalanced quotations and employer-argument context problems. The recovered dismissal does not make it an approved summary of every remedy.
- Lopez still includes the earlier award in adaptive mode and does not explicitly explain no reinstatement/separation pay and the final rejection of damages. The final modification is now visible, but all material outcomes are not guaranteed covered.
- Azores retains the detached allegation in adaptive output. The new flag requests review; it does not rewrite, remove or repair that allegation. Numbered labels filtered as fragments can also force manual review even if a small list would otherwise fit.
- Error-list detection supports the declared explicit grammar only. It is not a general attribution, entity-linking or coreference model. Coreference means determining what a pronoun or reference points to. Longer lists or differently worded rebuttals remain unresolved or undetected beyond the bounded scan.
- Unsupported order wording with neither a recognized completed action nor a formal closing can still escape the fallback. The last complete block remains a heuristic, not proof of which court’s order is final. A colon continuation is treated as closing material; arbitrary substantive directions attached to that closing are not separately interpreted.
- General news conclusion gaps, including GMA’s changed certainty and Panay’s registration deadline, remain unchanged. No fresh supported consumption-safety examples have been supplied.

These are acceptable boundaries for a bounded local improvement, not a basis for production acceptance. The empirical finding is preservation on the other 78 known inputs, not a universal no-regression guarantee.

## Fresh validation and user action

A new single read-only SELECT is ready at `data/reports/summary-ruling-attribution-2026-12-04/export-server-articles.sql`. It reads source names from the database lookup through the existing query structure. It excludes all 81 reviewed inputs and historic fingerprints, uses seed `2026-12-04-v524-server-1`, and samples up to eight general sources plus two additional court-cue and two consumption-safety-cue rows. The court cue includes the expanded concluding opening but remains broader than module support. No quality-based replacements.

Run the whole SQL on the expanded server, then export its result grid as UTF-8 CSV with headers and full bodies. The query does not save a file automatically. Fewer rows, including missing challenge cohorts, are valid. Return the CSV for review. The revised SQL has not been executed or EXPLAINed; it reuses the previously checked structure with changed hashes, seed and court cue. Full source-pool inventory is still unavailable, so global seeded ranking cannot be independently reproduced.

`server-validation-plan.json` freezes the query and both module hashes. Before generating fresh outputs, preserve CSV bytes, check eligibility/novelty, read full bodies and record source expectations. Do not tune during validation; report general and challenge cohorts separately. All 81 existing inputs are development evidence. No additional code change should be justified as fresh validation on these same articles.

GPT-6.1 Sol medium is recommended for the next scoped supplied-source review. No model setting was changed. A fresh chat is optional using the updated handoff; do not create or switch chats without user agreement.
