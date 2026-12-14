# V5.2.6: bounded final-order and eligibility context

## Practical outcome

Retain V5.2.6 as a small local improvement within the existing resource limits. It recovers one observed court's final outcome and exposes one observed omitted eligibility qualification through review routing. It does not attempt perfect coverage, raise summary budgets, rewrite source text or add a writing model.

The court example's adaptive candidate moves from GPT `needs_correction` to `borderline`: useful for a limited overview of the dispute, appeal result and reprimand, with the enforceable-sale holding still implicit. The output is **310 words instead of 437**, with the same ten sentences. The jail-congestion candidate keeps its seven sentences and 260 words; it gains an explicit review flag because the linked eligibility context cannot fit. That is a routing improvement, not a repaired summary.

This continues the user's practical goal: secondary omissions and awkward wording are acceptable; material missing outcomes or qualifications should be recovered where possible and exposed where the budget prevents recovery. Review can be performed by GPT as requested. `MANUAL_REVIEW` is the existing pipeline status, not a requirement that the reviewer be a human.

## Existing flow and demonstrated gaps

The flow remains prepared article → rank source sentences → reserve important facts → expand bounded linked context → retain text, status and flags. The existing summary worker and post-processing service consume the same result interface. The summarizer uses standard-library rules and lexical ranking; it has no learned parameters to train.

Two actual limitations were demonstrated in the GPT pilot:

1. The final-order recognizer accepts passive wording such as “the petition is denied,” but not “the Court hereby DENIES the petition.” In court 211419 the latter is followed by affirmance, a reprimand, costs and `SO ORDERED`. The old candidate omits the actual final outcome and includes potentially confusing intermediate discussion.
2. OneNews 222484 gives a conditional eligibility rule, an immediately following additional allowance, and a referential restriction. Selecting only the first sentence can obscure the article's distinction between plea bargaining and probation. The existing dependencies cover quotations, pronouns, named parties and recognized orders, but do not link this explicit three-sentence structure.

The change belongs in the existing recognizer and dependency planner. Acquisition/preparation and publisher arithmetic are separate concerns. Original inputs, source assumptions and publisher inconsistencies remain unchanged.

## Design and alternatives

`intelligence/summary/mediaSummarizer.py` is V5.2.6. No new helper, engine, dependency, source-specific condition or configuration path was introduced.

Extend the existing action pattern to accept `Court` followed by optional `hereby`, an active `grants`, `denies`, `dismisses`, `affirms`, `reverses` or `sets aside`, and an explicit petition/appeal/motion/case/application/complaint/judgment/decision/resolution object. The unchanged order mechanism still requires a recognized concluding opening and `SO ORDERED` within four following sentences. It retains the full order block except existing costs-only exclusions. This recognizes textual disposition; it does not infer a court's reasoning or resolve quoted earlier rulings. Existing ambiguity and quotation flags still apply.

For local eligibility context, recognize a rule containing `allows`/`allowed`/`permits`/`permitted`/`eligible` and `only`, `when`, `if` or `provided` within 160 characters; require the immediately next sentence to say `also allowed`, `also permitted` or `also eligible`, with at least three shared non-stopword terms. A stopword is a common function word such as “the” excluded by the existing tokenizer. This overlap reduces links between adjacent but unrelated topics; it is not proof of semantic identity. Optionally include the immediately following `However`/`Nevertheless`/`But` sentence with a bounded `not [be] allowed/permitted/eligible` and explicit `such/these/those instances/cases/circumstances` reference.

Represent those two or three sentences as bidirectional dependency links. Selecting any member requires the linked group, so an added allowance cannot appear detached from its framing. The existing queue handles overlapping links and other dependencies. If the group cannot fit or crosses filtered text, keep the ranked candidate and add `ELIGIBILITY_CONTEXT_NOT_SELECTED`; preserve its text under review status. No sentence is paraphrased or corrected.

An example is the supplied jail article's rule describing eligibility for plea bargaining **and probation**, followed by additional quantities eligible for plea bargaining and the restriction on probation in those instances. This illustrates coverage against that historical article, not current legal advice or validation of current thresholds.

Both changes reuse existing operations. The rule scan is linear over sentences, with bounded regular-expression spans and small local groups; it reuses already-computed token counts. The existing graph size, input limit, adaptive allowance of two context sentences, adaptive cap of ten sentences, and fixed-three cap remain unchanged. Actual summaries can contain fewer words after replacement; no length or latency guarantee follows from a single run.

Alternatives were deliberately limited:

- Raising budgets could retain more detail but creates longer excerpts and still does not establish correct attribution. It was not necessary for the observed court improvement.
- Removing a risky selected finding merely to make prose easier could silently lose material information. Existing behavior instead retains and flags an incomplete dependency group.
- Generic response boosting previously displaced central findings and remains rejected. This change does not revive it.
- A writing model adds resource cost and can distort incomplete evidence. It is not required for this bounded improvement.

## Known-evidence comparison

The pre-generation plan and frozen baseline were saved before editing. Frozen V5.2.5 and V5.2.6 each run on all 97 known articles with adaptive and fixed-three settings: **388 outputs**. Bodies use the prior locally cleaned/assumed-fixed corpus, without new cleanup. The V5.2.5 adaptive results reproduce the earlier saved baseline exactly after normal JSON tuple/array serialization.

| Setting / article | Change | Remaining limit |
| --- | --- | --- |
| Adaptive court 211419 | Final denial, affirmance and reprimand replace intermediate forum-shopping discussion and a detached bank-authority claim. 437 → 310 words; ten sentences in both. | Quotation/citation defect remains; the substance of the enforceable-sale holding is implicit. Still `MANUAL_REVIEW`. |
| Adaptive OneNews 222484 | Text unchanged. `AUTO_CANDIDATE` → `MANUAL_REVIEW` with `ELIGIBILITY_CONTEXT_NOT_SELECTED`. | Existing context allowance is already occupied. Additional allowance/restriction cannot fit, and source arithmetic remains uncorrected. |
| Fixed-three court 211419 | The final petition denial replaces an intervention passage. 126 → 93 words; three sentences in both. | Full order cannot fit alongside ranked context. `OPERATIVE_RULING_NOT_SELECTED` replaces the recognition warning; quotation flags remain. Still needs correction. |

The other **95** adaptive text/status/flag tuples remain identical; the other **96** fixed-three tuples remain identical. All four GPT-accepted pilot candidates are unchanged. This establishes preservation of those outputs, not a new quality judgment for all 97. Adaptive routing is now 78 automatic and 19 manual, compared with 79 and 18; these are routing counts, not accuracy.

All 388 outputs pass input hashes, normalized source-span membership, original-body membership, ordered unique selection, joined text and sentence-cap checks. All manual candidates retain nonempty text. Ninety-seven adaptive candidates also match the existing worker's text/status/flags/version and synthetic identity. A source span is a start/end location of selected text in the cleaned article; whitespace normalization accounts for existing multiline formatting. These are research model evaluations and artifact checks, not a unit/integration test-suite run. No tests were added, changed or run under the project's commit-only test workflow.

## GPT follow-up and limits

The same user-approved GPT-6.2 Sol reviewer at high effort reassessed the two changed pilot articles, including the fixed-three court variant. It had already read their full unchanged sources. This continuation uses prior context; it is **not blind**, not an independent reviewer and not fresh validation. The other fourteen pilot candidates were not relabeled. All **19** follow-up source/candidate quotations match their supplied text exactly; the previous raw review is preserved unchanged. Quotation matching does not certify every interpretation.

- Court adaptive: `borderline`, improved. Reliable limited appeal-result/reprimand overview; enforceable-sale substance remains implicit and a citation is cut off.
- Court fixed-three: `needs_correction`, improved. Petition failure is recovered, but what was affirmed and the reprimand are omitted.
- OneNews adaptive: `needs_correction`, unchanged text. The new flag correctly exposes the recognized context gap; it does not repair eligibility coverage or the publisher's percentage wording.

Combining these two adaptive follow-up labels with the fourteen unchanged pilot candidates gives a tracking roll-up of **4 acceptable, 5 borderline and 7 needing correction**. The earlier blind labels were 4/4/8. This roll-up is a contextual development comparison, not a new blind review of all sixteen or a population success rate.

Each new mechanism has one observed positive case in this known corpus. Other active-order variants, other eligibility wording, alternative clause order, longer-range qualifications, implied responses and source correctness are not validated by these results. Long legal reasoning, audit-response balance and general attribution remain unresolved. The new flag catches only its explicit supported structure; absence of it does not establish complete scope.

## Decision and next boundary

Keep this version and stop this iteration here. It improves a material outcome while shortening that example and flags a recognized budget failure without expanding the excerpt. There is no need to pursue a perfect synopsis or train a new model to obtain those benefits.

For the limited pilot, use GPT's acceptable or explicitly scoped borderline judgments as evidence of usefulness, retaining candidates and their labels. Correction cases remain visible for correction; merely changing their routing is not acceptance. Broad automatic reliance is not justified by this small known sample. Any later improvement should address another demonstrated material relationship within a separately bounded design, rather than relabel unchanged articles or add an expensive writing stage by default.

Three points to explain to a senior: the recognizer now understands an observed active final-order form; linked eligibility context is included only within the existing budget and otherwise flagged; useful limited summaries can improve without growing longer or adding model inference.

## Artifacts and unchanged boundaries

Open `data/reports/summary-bounded-context-2026-12-04/review.html` for the three changed setting/article combinations, before/after candidates, review status, follow-up GPT judgments and exact evidence. The directory preserves the pre-change plan, both frozen modules, all 97 inputs, 388 outputs/audits, worker results, changes, follow-up inputs/results, checks and hashes. Research artifacts are ignored by Git; this document records the durable decision.

The source file's V5.2.6 SHA-256 is `8b04abe3b7c71bbc8998058783f2238034e2d0732f06319c108fa0614d58b27c`. The user-modified mapping workbook remains `bfb4d4743a06a02a0755d25678ded12512dba0114989fa88eb3e55e7fdfc7736`. Source acquisition/preparation, service code, Excel files, CSV exports and database records were not changed during this iteration. No new dependency, model download, training, commit, push or deployment occurred.
