# V5.2.7 assessment on the eight fresh Query 6 articles

## Decision and scope

The user chose V5.2.7 within the existing resource budget and authorized the next fresh assessment. Keep that implementation frozen as a fast, source-linked draft tool. The fresh results support visible review routing, not unattended factual approval. No additional model experiment, source-specific cleanup, training or rule patch was performed. This decision supersedes the earlier suggestion to investigate a stronger hosted writer as the immediate next step.

**Contextual GPT review: 2 acceptable, 2 borderline, 4 needing correction.** Borderline means useful orientation with a stated material limitation; it is not acceptance for unrestricted standalone use. These are counts on eight selected articles, not population accuracy or a production qualification. The review explicitly tolerates secondary omissions, rough prose and incomplete lists when the central meaning survives.

## Where this fits in the flow

Original exported article → frozen V5.2.7 sentence selection → existing structural routing → separate GPT meaning review → evidence audit → saved report. Structural routing checks the output shape and textual relationships; semantic review assesses whether the selected text conveys the source meaning. The latter was a one-off approved GPT assessment, not an installed production gate.

V5.2.7 used `engine="hybrid"`, `sentences=0` (adaptive sentence count), and `max_input_chars=140000`, matching the current post-processing service. Eight calls took 0.1543 seconds in total on this workstation, excluding GPT review and report creation. This is a small local observation, not an end-to-end throughput benchmark. No local language model was loaded or requested. Every output is nonempty, 67–324 words; the longest original article is 5,015 words and was supplied without clipping. A 300-word limit from the earlier generative-model prompts is not a V5.2.7 constraint.

## Article-level outcomes

| ID / source | Existing routing | GPT assessment | Main finding |
| --- | --- | --- | --- |
| 309135 / INTERAKSYON | MANUAL_REVIEW | needs_correction | The overview identifies the recurring ouster allegations and preserves Sabio’s denial and Duterte’s account of Xi’s assurance. By running different officials’ statements together, it obscures who promoted the claims and who said the military had no information corroborating them. |
| 179158 / GMA_NEWS | MANUAL_REVIEW | needs_correction | The lead correctly reports denial of bail in the P75 million plunder case. The summary leaves the first of Marcoleta’s conflicting descriptions implicit and removes the reason the court gives for treating the payments as gifts. As a result, its explanation of the bail ruling is misleading. |
| 35 / PCIJ | AUTO_CANDIDATE | needs_correction | The lead captures the interviews’ glimpses of the nominees’ personalities. The rest gives disconnected answers from different justices without speakers or enough context, and leaves out the selection that the interviews informed. That makes the summary unreliable as a standalone overview of the article’s account of the shortlist. |
| 237386 / US_TREASURY | AUTO_CANDIDATE | borderline | The overview conveys the Treasury announcement, which agencies took action, the grounds, and the bank’s admission in the FinCEN resolution. It gives the announced lower bound and agency amounts without establishing how they relate, and its $5 billion heading omits the timeliness qualification used in the body. |
| 211348 / SUPREME_COURT_PH | AUTO_CANDIDATE | needs_correction | The summary identifies the dispute and recounts the Labor Arbiter’s earlier award, but omits the Supreme Court’s operative ruling. It ends on an award of three years’ back wages plus separation pay even though the final order deleted back wages and retained separation pay. |
| 31685 / SEC_PH | AUTO_CANDIDATE | acceptable | The summary describes the investment offerings and preserves the advisory’s main warning that the two sites are unregistered and lack authorization to solicit public investments. It keeps Blazing Traders’ promise of fast growth in the context of what the service markets. |
| 300058 / PANAY_NEWS | AUTO_CANDIDATE | borderline | The summary identifies the governor’s proposed intervention, the parties, the reported debt and the May 12 threat to supply. It repeats an early source sentence that makes the cutoff sound more definite than the councilor’s later description of what would happen if the bill remained unpaid. |
| 300723 / DTI_PH | AUTO_CANDIDATE | acceptable | The summary reports the DTI sweep, the ₱53 million combined value, the online test buys, the ceramic seizure and the certification requirement. The appliance-specific breakdown would make the components easier to follow. |

## What the routing can and cannot tell us

The six `AUTO_CANDIDATE` outputs contain two acceptable, two borderline and two correction cases. Both `MANUAL_REVIEW` outputs need correction. Automatic checks caught concerns in the two manually routed cases but missed material problems in the PCIJ interview and Supreme Court summaries. Do not interpret automatic routing as verified factual quality. This is not a reason to hide manually routed text: all eight complete candidate texts are retained alongside their status, flags, full source and separate GPT judgment.

The court case is the clearest limitation. Its source explicitly deletes back wages and retains separation pay. The summary ends on the earlier award granting both, omitting the final decision. Exact copying prevents invented words, but selection can still mislead. The PCIJ case similarly copies real answers while losing who said them and the shortlist outcome. These are selection failures, not missing source content.

## Source acquisition remains a separate responsibility

GMA 179158 still contains the embedded `Other Stories` block in this export. The prior source-owner handoff remains applicable: remove related-story text at acquisition and reprocess the affected record. The summary does not select those unrelated headlines, so its missing bail reasoning must not be attributed solely to the contamination. The needed reasoning is present in the saved article. PCIJ 35 has the previously reported trailing site widget; the long interview itself is legitimate content, not material to discard to fit a budget.

Treasury 237386 quotes an aggregate lower bound and three agency amounts but does not explain offsets or reconciliation. This assessment does not invent an offset or declare a corrected total. Ask the source owner to verify the export against the original publication before treating that uncertainty as a proven acquisition defect. Separately, the source body qualifies the suspicious-activity problem as failure to report on time; the selected heading loses that distinction. Water 300058 likewise has an early definite-sounding source sentence and a later explicitly conditional cutoff; the summary selects the former. Source wording and selection effects are distinguished in the raw review.

## Evidence and preservation

The approved reviewer was GPT-6.2 Sol at high reasoning effort. It reported reading all eight full sources. It knew the method from conversation context but did not receive automatic status or flags in the review packets. This is contextual GPT review, not independent blind evaluation, human labeling, or a gold standard. Raw review JSON was frozen before joining judgments with routing in `assessment.json`. No labels were revised after the join.

All 49 reviewer evidence quotations were independently checked as exact substrings of the saved source or candidate. Every selected sentence also matches its recorded span in the cleaned source. These checks validate traceability, not completeness or the correctness of every GPT judgment. The CSV, original-body JSONL, V5.2.7 source and user-modified Excel workbook remain hash-identical to their pre-run snapshots.

Open `data/reports/summary-v527-fresh-query6-2026-12-05/review.html` for the complete reviewable output. `plan.json`, `results.json`, four neutral review packets, four raw reviews, `evidence-audits.json`, `assessment.json` and `manifest.json` preserve inputs, settings, complete candidates, decisions, timing and fingerprints. Research artifacts are Git ignored and need separate preservation when moving machines.

## Practical use and next boundary

Keep V5.2.7 unchanged and present its summaries as source-linked drafts. Use the existing manual-review tag without suppressing candidate text. For these eight records, keep borderline qualifications visible and do not treat correction cases as approved standalone summaries. This report does not write those labels to the database or change production status values.

No further architecture experiment or rule-tuning cycle is scheduled under the resource decision. A staging pilot would need the agreed review step for all candidates, including automatic ones; the current pipeline does not automatically invoke GPT. Automatic publication cannot be justified by these results. Deployment, database writes and a new production GPT gate are separate implementation decisions, not effects of this assessment.

No tests were added, changed or run. No production code, spreadsheet, original CSV, source body, branch, commit or deployment was changed.

## Targeted software verification — 2026-12-13

At the user's explicit request, ran the existing tests in the project's vv-env runtime through RTK: `rtk pytest test/unit/transforms/test_media_summarizer_v5.py test/unit/transforms/test_media_summary_handler_v5.py test/unit/adverseMedia/test_media_post_processing.py -q`. Result: **31 passed**. This verifies the existing software assertions; it does not supersede the eight-article semantic assessment. No Python files or tests were edited and no commit was created.

Read-only inspection found no direct regression assertion that a nonempty MANUAL_REVIEW candidate survives prepare_batch, or that missing/oversize candidates remain null there. Proposed next test-only change: extend test/unit/adverseMedia/test_media_post_processing.py with those payload cases, and test/unit/transforms/test_media_summarizer_v5.py with the input-character boundary. Under the updated Python-change approval rule these edits await explicit approval after this explanation. Production algorithm and statuses would remain unchanged; no external services, source repairs, or Excel writes are needed.

Current length behavior: 140,000 characters is an input-body cap; oversize input returns MANUAL_REVIEW/OVERSIZE_INPUT without a candidate. Output is selected sentences joined into one plain-text paragraph, with adaptive targets of one to eight sentences and bounded context expansion up to ten. There is no configured output character or word cap. The saved eight outputs measure 395–2,122 characters and 67–324 words; these are observed values, not promised limits. Prefer an expandable application preview while preserving complete text, status and source link.
