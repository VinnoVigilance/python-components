# GPT-6.2 Sol review of the V5.2.5 pilot

## Outcome and operational decision

The user approved GPT labeling in place of human labeling for this pilot. A separate GPT-6.2 Sol reviewer at high reasoning effort read all 16 full supplied articles and judged their frozen V5.2.5 candidates: **4 acceptable, 4 borderline, 8 needing correction**. The judgments are GPT-reviewed, not human labels or verified truth.

Use the four acceptable candidates as limited-overview examples for this pilot. Keep borderline and correction candidates visible with their review outcomes. This sample does not support automatically accepting all V5.2.5 output; five of its twelve automatically routed candidates need correction under the GPT rubric. The four manually routed candidates receive one borderline and three correction labels. These are sample counts, not a population accuracy rate.

GPT can be the pilot reviewer as requested. This one-off run does not install a GPT review gate in the production pipeline. A future gate would evaluate article plus summary and separately store its decision and evidence; the existing summarizer status alone cannot supply that judgment. No deployment, database update, source repair or summarizer tuning occurred in this step.

## Flow, model and blinding

The input flow is the previously prepared article body → frozen V5.2.5 candidate → GPT semantic review → evidence validation → labeled report. Semantic review means checking whether the selected sentences preserve the article's meaning, including central outcomes and attribution. It is different from checking whether sentences were copied exactly.

The requested model and effort were explicitly selected for the separate reviewer invocation: `gpt-6.2-sol`, `high`, with no inherited conversation. High effort suits the long legal decisions and the need to distinguish quoted earlier reasoning from final outcomes; it has additional reasoning/runtime overhead. No global or active-chat model setting was changed. No external API credential, model download or Ollama inference was needed.

Sixteen shuffled, opaque-ID packets contain only title, source, complete body and candidate summary: 30,848 source words in total. Routing status, flags, prior judgments and expected outcomes were withheld from the reviewer. The reviewer was instructed not to read other reports or browse externally, to treat article content as evidence rather than instructions, and to read every full body. It reported completion of all 16, including the longest court body in contiguous sections. This full-reading claim is an execution attestation, not something quote membership alone proves.

After the reviewer wrote its results, that raw JSON was fingerprinted and left unchanged. Only then were original article IDs, previous assistant labels, routing and flags joined for comparison. Thus the separate reviewer was blind; the parent compiling this report had access to earlier work.

The practical rubric accepts secondary omissions, minor awkwardness and incomplete lists when no false completeness is implied. Borderline means a useful core overview with a meaningful stated limit. Correction means a missing or confused central outcome, material response/qualification or attribution, misleading relationship/chronology, or coherence that prevents safe standalone interpretation. No numerical target was introduced after seeing the results.

## Article-level labels

| Article / source | GPT label | Summarizer routing | GPT reason |
| --- | --- | --- | --- |
| 309176 / INTERAKSYON | borderline | AUTO_CANDIDATE | The memo, the pattern and a concrete example come through. The summary can orient a reader to the Justice Department request, but the history it gives ends at Licuanan’s initial resistance and skips the scope of the earlier directive. |
| 300023 / PANAY_NEWS | borderline | MANUAL_REVIEW | The mayor’s goal, the new amount and his main strategies are recoverable from the summary. It works as a rough account of his cityhood ambition, with a meaningful gap in why the town had fallen short. |
| 33 / PCIJ | needs_correction | AUTO_CANDIDATE | The headline finding and amounts survive, but the summary omits the agency’s response to the central audit finding and presents a historical warehouse lease without the audit finding that made it relevant. |
| 633 / DOJ_PH | acceptable | AUTO_CANDIDATE | It accurately gives the result, attributes it to the relevant report and council, explains the standard and cites the work recognized. The distinction between meeting the standard and ending trafficking is preserved. |
| 222484 / ONENEWS_PH | needs_correction | AUTO_CANDIDATE | The overview retains the fall in congestion and the audit office’s qualification. It selectively states legal thresholds in a way that can mislead readers about the scope of plea bargaining and reproduces an inconsistent description of the size of the drop. |
| 179124 / GMA_NEWS | acceptable | AUTO_CANDIDATE | The event, participant, place, date and attributed significance make a coherent standalone overview. |
| 211420 / SUPREME_COURT_PH | needs_correction | MANUAL_REVIEW | The final paragraph survives, but the excerpts omit the court’s central finding and juxtapose a rejected earlier calculation with the operative order as though both were the same court’s reasoning. |
| 211419 / SUPREME_COURT_PH | needs_correction | MANUAL_REVIEW | The summary contains useful facts about the dispute and the quoted price, but leaves out the operative judgment and places opposing passages side by side without enough attribution to distinguish the Court’s holdings from the bank’s arguments. |
| 300653 / UK_GOV | borderline | AUTO_CANDIDATE | The summary accurately conveys the broad opportunity, risks and offer of cooperation. It works as a short account of the UK’s position, but it says little about what the speech asks countries to do. |
| 211431 / SUPREME_COURT_PH | needs_correction | MANUAL_REVIEW | It states the question, identifies the applicable rule and reproduces the operative order, but it omits what the restored orders actually did and inserts an unexplained sentence from a precedent. The result remains hard to interpret without the article. |
| 309191 / INTERAKSYON | needs_correction | AUTO_CANDIDATE | The introductory context and Robredo’s request survive, but the summary omits the decision that prompted the request and the account of the tribunal’s authority that the headline promises. |
| 300829 / PTV | acceptable | AUTO_CANDIDATE | The summary preserves the occasion, date, service-access rationale and wider reform context. The flattened list is awkward but understandable as supporting context. |
| 222430 / ONENEWS_PH | needs_correction | AUTO_CANDIDATE | The candidate retains the rivalry, the rumor of a campaign to discredit Albayalde and his claim about earlier charges. It skips both Magalong’s specific allegation against him and the announced fresh investigation, making the status of the controversy hard to understand. |
| 237353 / US_TREASURY | acceptable | AUTO_CANDIDATE | It gives the primary target, activity at issue, supporting designations and the companion seizure. The latter half is less useful for an overview because it prioritizes generic penalty and reporting language, but it does not erase the main action. |
| 300159 / OMBUDSMAN_PH | borderline | AUTO_CANDIDATE | The first two sentences work as a general ceremony overview and identify the Ombudsman’s role. The unexplained single name provides an incomplete account of the announcement’s specific focus, so the summary is useful for the event rather than for identifying the award cohort. |
| 32 / PCIJ | needs_correction | AUTO_CANDIDATE | The summary keeps several valuable procurement facts and a reference to a forensic examination, but leaves out the commission’s central position on the election outcome and narrows a comparison of explanations to a single price example and a claim about mismatched supplies. |

## What changed versus the earlier assessment

Nine labels match after mapping the earlier terms to the new rubric; seven differ. Agreement with the prior assistant is a consistency comparison, not accuracy against a human reference. Neither assessment is silently overwritten.

| Article | Previous assistant | Blind GPT |
| --- | --- | --- |
| 309176 | acceptable | borderline |
| 300023 | needs_correction | borderline |
| 222484 | acceptable | needs_correction |
| 300653 | needs_correction | borderline |
| 237353 | borderline | acceptable |
| 300159 | acceptable | borderline |
| 32 | borderline | needs_correction |

OneNews 222484 is the most consequential stricter judgment. The earlier assessment accepted it as a limited progress/continuing-overcrowding overview. GPT flags the selected plea-bargaining-and-probation thresholds because the article separately describes a higher possession range permitting plea bargaining without probation. GPT judges that selective presentation potentially misleading. This is a supplied-article scope assessment, not confirmation of current law. It separately flags the source's own use of “by 174 percent” for rates differing by 174 percentage points; that wording originated upstream and was copied, not invented by the summarizer. Fixing source arithmetic alone would not resolve the coverage issue.

PCIJ32 is also stricter: GPT considers the omitted commission claim about replacement of defective items and the credibility of the election a material qualification. Abas's technical-mismatch explanation is present, so the defect is not total absence of an official response.

The reviewer is more permissive for the Treasury action: it accepts the primary-target overview despite unnamed supporting firms and generic compliance text. It treats the cityhood and UK-speech candidates as borderline rather than requiring correction. This confirms that the rubric is not demanding every name, detail or policy priority in every article.

## Verification, limitations and next work

All 84 source/candidate evidence quotations match exact contiguous substrings in their packets. All 16 HTML candidate texts match the frozen candidates. Packet hashes, the raw reviewer-result hash, summarizer hash and read-only workbook hash remain unchanged. Exact quotations establish where evidence comes from; they do not prove each interpretation or severity judgment correct. The reviewer's confidence is self-reported, not calibrated accuracy. No unit/integration test suite was added, changed or run.

These are the same 16 known development articles used in the preceding assessment, under evidence-backed local cleanup plus explicitly assumed court-control removal. The GPT reviewer is separate; the data is not fresh. Tweets remain in the primary Interaksyon packets; the separate narrative-only sensitivity from the prior assessment was not relabeled in this run. Some publisher defects and blocked-source verification limits therefore remain. The full 97-article corpus was not GPT-labeled in this step, and there is no production-data success-rate claim.

Keep the summarizer frozen while consuming these labels. Prioritize material relationships illustrated by the correction cases: audit finding plus relevant response, allegation plus current investigative status, earlier versus final ruling, and a selected rule plus the qualification that changes its scope. Another writing stage cannot restore evidence that was never selected and would add resource cost. Any subsequent implementation or new reviewer mechanism should reuse existing paths and receive a separate scoped design; this one-off authorization is not a standing delegation workflow.

The practical takeaways are: GPT labeling can replace the pilot's manual labeling step; reviewer evidence and original routing must remain separate; passing source-span checks or obtaining an automatic summarizer status does not establish a useful standalone overview.

## Artifacts

Open `data/reports/summary-gpt-pilot-review-2026-12-04/review.html` for all 16 candidates, GPT labels, issue severity, exact source evidence, prior judgments revealed afterward and complete supplied articles. The directory preserves packets, randomized identity mapping, pre-review plan, integrity records, unchanged reviewer-authored results, joined labels, comparison counts and a SHA-256 manifest. Research artifacts are ignored by Git; this document is the durable project record.

Raw reviewer result SHA-256: `bc256640a80349d20c262ca8668ed439b9325a6d5c7f28b11b2a93ccee901923`. No commit, push or deployment occurred.
