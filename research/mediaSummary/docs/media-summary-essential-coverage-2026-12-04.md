# V5.2.3: essential outcome and consumption-safety coverage

Implemented locally on 2026-12-04 after the user authorized the next step. This extends the existing extractive selector, which copies complete source sentences; it does not add a writing model, source-specific acquisition path or new runtime dependency.

## Problem, design and trade-offs

The existing path is: clean body -> identify sentence spans -> detect textual features -> rank/select with reserved fact slots -> expand bounded context -> verify spans and assign review flags. Existing disposition features recognized convictions, acquittals and some dismissals, but not a court's explicit grant/reversal order. Existing safety features principally recognized medication-continuation advice, not consumption restrictions. Both gaps were demonstrated in the reviewed eight-article sample.

V5.2.3 reuses those mechanisms:

1. `features()` adds `SAFETY` for explicit unsafe/unfit/not-safe-for-consumption wording, direct do-not-eat/consume instructions, and safe-consumption exceptions introduced by “provided that” or “only if.” It keeps the entire source sentence, including locations and conditions when they are in that sentence. It does not infer a list of affected places or separately recognize every exception.
2. `operative_ruling_context()` recognizes a narrow document structure: a sentence starting with WHEREFORE or ACCORDINGLY (optional numeric footnote marker), a completed action on a petition/appeal/motion/case/application/complaint/judgment/resolution, and a standalone SO ORDERED within four following sentences. It groups the opening and linked sentences, excluding costs-only boilerplate. An operative ruling is the passage stating what the court orders; recognition is structural, not legal adjudication.
3. The last complete recognized block receives `OPERATIVE_RULING`. Multiple recognized blocks add `MULTIPLE_OPERATIVE_RULINGS` and require review. The last block is a heuristic; a later quoted precedent or footnote could still mislead it. The helper is needed because document-level order/closure cannot be determined from one sentence's vocabulary alone.
4. The existing reserved-slot selection gives the operative opening first priority; safety follows existing qualification/disposition priorities. The opening is selected before its linked affirmation/directions. Existing context expansion requests the linked ruling sentences as a group. The adaptive allowance remains two beyond target, maximum ten; fixed counts keep their hard cap. If the full recognized group cannot be retained, `OPERATIVE_RULING_NOT_SELECTED` requires review. Missing recognized safety adds `SAFETY_NOT_SELECTED`.

Example: the supplied FPHC decision includes an earlier denial, then “ACCORDINGLY, the petition is GRANTED; ... REVERSED and SET ASIDE ...”. The latter now receives a reserved slot. It does not imply ownership was finally awarded. The shellfish article now selects the source sentence listing the four affected areas and conditional food-safety exception instead of the bulletin-signatory sentence.

Simply appending the last sentence would select bylines, footnotes or boilerplate. Matching every “denied” would conflate procedural history and current decisions; an older article contains both an earlier dismissal and a later petition denial. A model selector could cover more phrasing but adds memory/latency and the factual risks observed in earlier 4B experiments. The chosen rule is cheap and inspectable, with explicitly limited coverage.

## Development evidence

Preserved frozen V5.2.2, exact inputs and a final V5.2.3 snapshot under ignored `data/reports/summary-essential-coverage-2026-12-04/`. Compared all 64 previously reviewed articles: the earlier 56 plus the latest eight, under adaptive and fixed-three settings. That is 256 candidate outputs. These are development examples, not unseen validation. The first development pass is separately preserved; it exposed costs-only boilerplate causing spurious missing-group flags and a fixed-count ranking that could choose an affirmation before the opening denial. The final implementation excludes costs-only text and anchors the opening action.

Five of 64 adaptive candidate texts change; 59 remain identical. Five fixed-three texts change as well. No other result records change. The changed cases are:

| Record | Improvement | Trade-off / remaining issue |
|---|---|---|
| GMA 179191 | Adaptive summary retains all four affected locations, unsafe-consumption warning and conditional exception. | Drops bulletin signatory; longer because all details share one long source sentence. Fixed-three is manual for excessive article coverage. |
| Supreme Court 211386 | Includes final grant, reversal and instruction to admit intervention. | Drops background PCGG restitution sentence; remains manual with unresolved quotations and a long extract. |
| Supreme Court 202803 | Includes petition denied and lower decision affirmed. | Drops procedural introduction and an earlier reconsideration denial. Adaptive quotation defects remain. Fixed-three clears a structural flag, without establishing factual acceptance. |
| Supreme Court 193360 | Includes final denial and affirmation. | Drops historical compromise waiver and discussion of a different cited case. Multiple complete ruling blocks require manual review; fixed-three cannot fit the linked affirmation. |
| Supreme Court 207077 | Includes denial, affirmation and direction to proceed with hearing. | Displaces introductory dates, distributorship term and some filing history. This does not establish a balanced account. Fixed-three cannot fit all linked directions. |

Adaptive routing moves from 55 automatic / 9 manual to 54 / 10 because the multiple-ruling article now requires review. Fixed-three routing moves from 50 / 14 to 49 / 15. Those counts describe mechanical routing, not quality acceptance. In particular, OneNews's engagement conclusion, Interaksyon's tweet contamination and Ombudsman's quotation framing are unchanged.

## Verification

All 256 saved candidate outputs pass body-fingerprint, exact-source-span, joined-text, unique source-order, nonempty-text and absolute/fixed sentence-cap audits. All manual candidates have text. Python syntax parsing and Git whitespace checks pass. No tests were added, modified or run, following the user's commit-only test policy.

Summarization calls for 64 adaptive inputs took about 0.57 seconds for each version, and fixed-three about 0.52 seconds each in one local pass. This does not establish a performance difference or include startup, retrieval and review. No Ollama inference or model download was required.

## Limits and next step

This does not recognize every final decision, general article conclusion, safety instruction or adverse event. Unusual openings, missing closure, longer blocks, quoted rulings and multiple opinions remain limitations. The absence of a coverage flag means no recognized omission was detected; it is not proof of completeness. Separate sentences holding exceptions or geographic scope are not generally linked. Prioritizing an outcome can remove useful background. Source copying prevents rewriting but cannot guarantee the right selection.

Keep this bounded local improvement and validate it on genuinely new articles before production acceptance. The 64 reviewed inputs are development data. Freeze fresh inputs, versions, settings and source expectations before inspecting candidates; report court/safety examples separately from general articles. Do not select only success cases or claim population accuracy from a small convenience sample. For the next comparison, expand the export exclusion set to all 64 reviewed inputs and use a new recorded seed. No further implementation tuning was done after the final comparison in this phase.

Report entry point: `data/reports/summary-essential-coverage-2026-12-04/review.html`, showing full manual and automatic texts, both settings and expandable full sources. Exact outputs, changes, audits, fingerprints and review notes are alongside it. These files are local and ignored by Git; this tracked document alone does not preserve their bytes on another machine.

Branch remains `feat/media-summary-quality-research`. No Excel edits, database writes, backfill, commit, push or deployment occurred. The existing service continues retaining manual-review candidate text and status; no frontend badge or historical backfill was added. GPT-6.1 Sol medium is a reasonable model/effort choice for the next scoped review; no model setting was changed.
