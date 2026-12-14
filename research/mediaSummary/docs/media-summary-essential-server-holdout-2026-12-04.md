# Fresh server comparison of V5.2.2 and V5.2.3

Completed 2026-12-04. User supplied `C:/Users/admin/Desktop/query 2.csv` after executing the prepared read-only server SELECT. This evaluates the frozen implementations; no summarizer changes were made to fit these articles.

## Result and practical interpretation

All ten summaries, statuses and flags are identical between versions. There is no demonstrated improvement on this sample. Of eight general articles, assistant review accepts four as limited overviews and marks four for review. Both additional court-cue articles need review. Report these cohorts separately: deliberate challenge cases do not estimate ordinary traffic quality. There are no food-safety-cue articles, so consumption-safety coverage remains unvalidated here.

“Usable limited overview” allows secondary omissions and minor editorial roughness. It does not mean every recorded expectation was met. In particular, the OneNews summary covers the opening controversy rather than the whole retrospective, and Ombudsman has a rough final reference. These are qualitative assistant judgments, not independent human labels or population accuracy. The user’s goal is an acceptable resource-conscious overview, not perfect detail retention. Missing final judgments, changed certainty or allegation attribution remain material failures under that goal.

| Cohort | ID / source | Both versions | Reason |
| --- | --- | --- | --- |
| General | 211409 Supreme Court | Needs review | Final petition denial absent; an alleged SEC error reads as an established finding. |
| General | 222457 OneNews | Usable limited overview | Opening Faeldon/GCTA controversy preserved; retrospective and hearing refusal omitted. |
| General | 300803 DTI | Usable limited overview | Seizure, units, value, location and date preserved. |
| General | 178245 PTV | Needs review | Isolated charges quotation lacks speaker/antecedent; weak first-operation detail. |
| General | 31649 SEC | Usable limited overview | Corporate registration versus missing investment authority remains clear. |
| General | 179189 GMA | Needs review | Earlier ramming allegation remains without the later uncertainty. |
| General | 300122 Ombudsman | Usable limited overview | Main graduation appeal retained; minor repetition/reference roughness. |
| General | 300006 Panay | Needs review | Event gist retained, but historical registration deadline omitted from action notice. |
| Additional court cue | 211416 Stellar | Needs review | Final challenge dismissal and upheld illegal-dismissal remedy absent. |
| Additional court cue | 211433 Lopez | Needs review | Earlier award retained; final modified backwage award and qualifications absent. |

Each version routes eight articles automatically and two to manual review (Stellar and PTV). Within the general cohort that is seven automatic and one manual; in the additional court cohort one of each. All manual candidates contain summary text. Automatic status means no implemented review condition fired; it is not factual approval. No frontend badge, deployment or stored-record backfill was performed.

## Where the court rules fail

An operative ruling is the court’s final order, as distinct from earlier procedural history or arguments. None of the three court bodies produced a recognized operative-ruling group:

- Stellar uses `IN VIEW OF THE FOREGOING`, outside the supported `WHEREFORE` / `ACCORDINGLY` opening.
- Lopez uses `WHEREFORE, the decision ... is hereby AFFIRMED ...`. The action pattern supports judgment/resolution and other named subjects but omits `decision`.
- Azores uses `SO ORDERED:` followed by judicial signatures. The supported standalone closure permits a period or exclamation mark, not that colon/signature form.

The export query intentionally used broader court cues. Matching its query cohort does not establish that the module supports the article’s final-order syntax. These are genuine boundary failures on the supplied data, not invalid rows to replace. Because no group was recognized, the missing-recognized-ruling flag never fired. Two cases therefore remained automatic despite material omissions.

Azores also demonstrates a deeper problem: copying exact sentences can turn an allegation into an apparent finding when its surrounding framing is dropped. Preserving source bytes prevents invented wording, but does not ensure the excerpt preserves the source’s meaning.

## Frozen evidence and integrity

Ignored local artifacts: `data/reports/summary-essential-server-holdout-2026-12-04/`.
Open `review.html` for all ten side-by-side candidate pairs, including manual tags, flags and expandable supplied bodies. `review.json` holds judgments. `outputs.json` preserves full results and selected spans; `source-expectations.json` records full-source expectations written before generation. `ruling-diagnostic.json` records recognition failures. Original CSV, SQL, plans and both modules are preserved.

- Original CSV: 69,964 bytes; SHA-256 `ec1c21e7cb77d5cfe557bc42f484e707b69790615485064b2e7b90a9305ad5ce`.
- V5.2.2 SHA-256: `f5ff2f1f0176259988412b92299943fb0cd3be0349c33f1af48453054a7cba34`.
- V5.2.3 SHA-256: `cfc6f9a270c721a251d534790e1421f5295a96eea9ddd140c1551b10d041f79a`.
- SQL SHA-256: `215dfdc55303f264228952fd6cd5de966b17c3257cec03f38be762fdf67254cb`.
- Settings: `engine=hybrid`, adaptive `sentences=0`, `max_input_chars=140000`; Python 3.11.9 in `vv-env`.
- Ten calls per version took approximately 0.448 seconds (V5.2.2) and 0.482 seconds (V5.2.3), one local run including initial setup. These are not rigorous speed comparisons. No language-model inference or downloaded weights.

All rows satisfy seed, supplied word count/body fingerprint, eligibility, cohort and prior exact-title/body exclusion checks. Eight general sources are distinct. All publishers were already known. A five-word overlap screen found no matches at Jaccard >=0.15 against the 71 prior inputs; that is not proof of semantic independence. Without the full server candidate pool, global seeded ranking and inventory coverage cannot be independently reproduced.

All 20 output audits pass: matching body fingerprint, exact selected spans, correct joined text, ordered unique selection, absolute ten-sentence limit and nonempty candidates. Integrity success does not override the semantic failures above. No obvious partial source body was identified in these ten supplied texts. No external source fetching or cleaning occurred.

## Recommended next development boundary

These ten articles are now known evidence, bringing the reviewed set to 81. Do not tune on them and describe the same inputs as fresh validation.

The next bounded design should strengthen the existing court recognition and context paths, with explicit supported final-order variants and clear treatment of unrecognized court outcomes. Also address how allegation/list framing survives selection. Before implementation, inspect how document/source metadata reaches the selector; avoid a parallel court summarization engine or source-name branches. A bounded structural parser plus existing context groups is cheaper and more auditable than adding a writing model, but requires declared syntax limits and fresh validation. Merely adding the three observed strings will not establish broad court reliability. Sending every court item to manual review is a conservative alternative, at the cost of review workload, and still requires retained useful candidate text.

For example, Lopez needs the final affirmed-with-modification award and income-deduction qualification; selecting an earlier reinstatement award is materially misleading even if every word is copied correctly. A successful next change should recover the final result or clearly flag the unsupported outcome, within the passage budget. Preserve working general summaries and measure any displaced useful context.

No new user action is required to complete this evaluation. Existing failures are enough to design the next change. After development, reserve genuinely new court variants and consumption-safety articles for validation; report general and challenge cohorts separately. Do not add a writing stage or claim production readiness from this result.

No tests were added, modified or run, following project policy. No Excel writes, database writes, commit, push, deployment or reprocessing occurred. Current work remains uncommitted on `feat/media-summary-quality-research`. For the next scoped design/review, GPT-6.1 Sol medium is recommended; escalate for difficult multi-file attribution design if needed. No model settings were changed.
