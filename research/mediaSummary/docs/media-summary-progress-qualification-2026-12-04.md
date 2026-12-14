# V5.2.5: preserve an explicit continuing-condition qualification

## Decision and place in the flow

Keep this narrow local improvement. Source owners can repair GMA, Interaksyon, PCIJ and the court's identified acquisition/preparation issues while summary development continues. Those fixes are assumed upstream responsibilities, not verified deployed in this comparison. Existing exports were neither replaced nor manually sanitized.

The current summarizer selects verbatim sentences using rules, lexical similarity and ranking. It has no learned weights to train. Changing those rules is development/tuning; training would mean learning parameters from examples, which this change does not do. Source preparation feeds the summarizer; summary text/status/flags then pass through the existing post-processing service. Manual-review candidate text remains retained.

Before production acceptance, evaluate the integrated source fixes and frozen summarizer together on independently reviewed fresh evidence. Clean input does not establish adequate summary selection, and a summary improvement does not verify a source fix.

## Demonstrated gap

OneNews article 222484, `Decongesting Jails`, reports the Supreme Court's position that its measures reduced congestion. The same supplied article attributes a qualification to COA: although congestion declined, it remains high and violates the cited standards. V5.2.4 preserves the improvement/measures but omits that qualification, giving a materially incomplete picture.

For a useful limited overview, retaining that qualification is more important than retaining every earlier caseload figure or every proposed program. This follows the user's practical target: secondary omissions are acceptable; an omission that removes a material qualification deserves attention.

## Implementation and alternatives

`intelligence/summary/mediaSummarizer.py` is now V5.2.5. Add one bounded `RE_PROGRESS_QUALIFICATION` pattern and map a matching sentence to the existing `QUALIFICATION` feature inside `features`. The unchanged ranking, priority-slot selection and bounded context mechanism handle it. No new function, source-specific condition, response category, model invocation or dependency was added.

Supported wording explicitly combines `while` or `although`, a specified improvement verb (`decreased`, `declined`, `fell`, `fallen`, `reduced`, `improved`), and a continuing condition expressed using `remain/remains/remained` or `still` followed by `high`, `severe` or `significant`. Each intervening segment is bounded to 220 characters. Up to two intervening words before the final condition are allowed. Recognition is sentence-local and case-insensitive; it preserves the entire sentence, including speaker, figures and uncertainty.

This is a textual qualifier, not a judgment that every high figure is harmful or that an earlier problem is legally resolved. Other wording, reversed clause order, multi-sentence relationships and general chronology/response attribution are unsupported.

Alternatives considered:

- The prior audit-response boost recovered responses but displaced main findings or selected unrelated updates. It remains rejected and was not restored.
- Adding all response sentences would exceed useful budgets and could promote irrelevant statements. This change targets the material balance demonstrated here.
- A writing model could produce smoother prose but adds resource cost and can distort incomplete selected evidence. It is not required for this bounded improvement.
- Leaving the automatic candidate unchanged would retain a demonstrated omission despite having the qualification in the collected article.

## Known-evidence comparison

Frozen V5.2.4 and V5.2.5 each ran on 97 known articles with adaptive and fixed-three-sentence settings: 388 results in total. Inputs were the existing 91 plus the six query-5 records. The plan was saved before generation. Only OneNews matches the new pattern in this development set. Only its text changes under either setting; the other 96 text/status/flag tuples remain identical per setting. Unchanged articles were not all manually re-reviewed for meaning in this round.

| Setting | Before | After | Assessment |
| --- | --- | --- | --- |
| Adaptive | Indices 0,1,5,17,18,19,20; improvement and court measures without COA's continuing-severity qualification | Indices 0,1,2,17,18,19,20; COA qualification replaces earlier caseload-growth background | Useful limited improvement; main event, attributed decline and measures remain. |
| Fixed three | Indices 0,19,20; detached `He said` reference; manual | Indices 0,2,19; qualification recovered, detached reference remains; manual | Not an independently usable automatic summary. Existing cap and review flag remain. |

The adaptive result stays `AUTO_CANDIDATE` without flags. The fixed-three result stays `MANUAL_REVIEW` with `ANTECEDENT_NOT_SELECTED`, retaining nonempty candidate text. Automatic status does not mean independently verified factual completeness.

The adaptive candidate still omits BJMP's proposed early-release program. That omission is acceptable for this limited overview of progress, measures and continuing overcrowding; this is not a claim that general response handling is solved. The source's differing 438/439.48 figures and `by 174 percent` wording remain verbatim and attributed. They were not silently corrected or independently verified as current statistics or legal guidance.

All 388 structural artifact checks pass source fingerprints, exact cleaned spans, original-text membership, ordered unique selection, joined output, adaptive/fixed sentence caps and nonempty candidates. These are research-output integrity checks, not unit/integration tests or semantic accuracy scores. No tests were added, modified or run, following the user's commit-only test workflow.

This is a retained development change with one observed positive case. It supplies no fresh positive validation of the new wording variants or population usefulness. No accuracy percentage or production acceptance is inferred. Additional independent evidence is required before claiming broad reliability.

## Evidence and boundaries

Ignored artifacts: `data/reports/summary-progress-qualification-2026-12-04/`. Includes all 97 unchanged inputs, frozen modules, pre-generation plan, all 388 results/audits, changed outputs, qualitative review, HTML comparison, timings, checks and hashes. Timing is a single local run and is not a performance benchmark.

No acquisition/normalization code, mappings, Excel files, service behavior or database records were changed. No source-specific workaround, model download/inference, commit, push or deployment occurred. Workbook and original query-5 hashes remain unchanged.

The next evidence step is independent validation after source-owner fixes are integrated, with material meaning reviewed alongside exact-text checks. The existing court-final-order gap and PCIJ finding/response relationships remain separate unresolved issues; this change does not resolve them. No further server export is necessary to inspect this development result.

GPT-6.1 Sol medium remains suitable for scoped supplied-source review/design. No model or effort setting changed.
