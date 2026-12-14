# Query 5: acquisition and summary review

## Standing boundary for summary research

The user explicitly requested that acquisition problems be identified and reported to the person responsible for that source. Check whether a defect exists in the collected body before changing summary selection. Verify suspicious passages against saved raw content or the publisher where practical, distinguish confirmed evidence from suspicion, and provide record IDs, URLs and expected behavior. Do not compensate for source-specific acquisition defects with summarizer functions. GMA Other Stories removal remains assigned to the acquisition owner; its deployed completion has not been verified here.

No acquisition, normalization, mapping or summarizer implementation was changed during this review. No Excel files were written. No tests, database writes, commit, push or deployment occurred.

## Acquisition checks: note for the source owner

Please review the following content-boundary issues. The evidence does not establish a need to change download transport or retries.

### Confirmed small extraction issue: Supreme Court record 211419

- URL: `https://elibrary.judiciary.gov.ph/thebookshelf/showdocs/1/33466`
- Local body selector: `#left .single_content`, in `config/mediaSources.yaml`.
- The exported body starts with `View printer friendly version`. The live HTML identifies this as an anchor to `/thebookshelf/showdocsfriendly/1/33466`, not judgment text.
- Joining the current container's text nodes with spaces, as the existing extractor does, exactly reproduces the supplied body after whitespace normalization.
- V5.2.4 selects the control in its opening excerpt. Exclude that specific UI control during source preparation, preserving the case heading, parties, decision text and final order.
- Headings, quoted letters, earlier orders and footnotes are genuine document content. Do not remove all legal quotations or citations as if they were unrelated news. Separating footnotes structurally is a separate design decision, not a demonstrated missing-download repair.
- The final denial/affirmation/reprimand is present in the supplied body but absent from the summary. That is a separate summarizer failure; removing the printer link will not fix it.

### Confirmed attribution-boundary concern: Interaksyon records 309176 and 309191

- URLs:
  - `https://interaksyon.philstar.com/breaking-news/2018/04/30/125860/doj-secretaries-not-the-first-courtesy-resignations-under-duterte-admin/`
  - `https://interaksyon.philstar.com/breaking-news/2018/04/19/125007/presidential-electoral-tribunal-power-marcos-robredo-recount/`
- This source uses the WordPress API, not the HTML crawler detail selector. The inspected path is API `content.rendered` → `html_to_text` → `PreparedBodyText` → `Content.BodyText`. The rule is in read-only `mediaPreNormalization.xlsx` row 35, and the body mapping in `mediaMapping.xlsx` row 16. The handler is `HtmlToTextHandler` in `transforms/preNormalization.py`.
- Applying the existing `inscriptis.get_text(html.unescape(...))` conversion to each live API content field exactly reproduces the corresponding supplied body after whitespace normalization. Thus there is no evidence here of a failed or repeated download.
- API HTML preserves one `blockquote.twitter-tweet` in 309176 and two in 309191. Flattening makes tweet text and the following author/date ordinary article text. In 309191, the summary selects the `LOOK: Vice President...` tweet sentence without its author/date. The more strongly worded protest tweet is not selected in this candidate.
- Review an explicit policy for embedded-content boundaries: keep the speaker/type associated with the text, or separate embedded social content from narrative while retaining related URLs. These tweets are editorially embedded evidence; blanket deletion of all blockquotes would lose relevant article material. No new representation or handler was implemented here.
- The Constitution sentence appears twice in the live API and twice in the live page: once as a paragraph and once as a pull quote. This is publisher-authored duplication, not proof of duplicate fetching.

### Confirmed minor footer noise: PCIJ record 32

- URL: `https://pcij.org/2019/08/15/lemons-poor-project-management-vote-gone-awry/`
- The existing `.entry-content` text-node extraction exactly reproduces the export after whitespace normalization.
- The container includes the `sharedaddy` Like widget and trailing `Related` label. These are page furniture. The source owner can exclude those specific elements while preserving narrative before them. The current summarizer already removes this trailing block, so it is not the reason for the reviewed candidate's coverage limitations.
- The incomplete passage `Other agencies, the official says,` is already incomplete in the live publisher paragraph, followed by Alvia's separate quotation. There are no missing words in that HTML paragraph for the current extractor to recover. Treat it as a publisher defect; do not reconstruct an ending or file it as a proven crawler omission. This does not rule out a better historical publisher copy existing elsewhere.

### Unverified source checks

- OneNews record 222484, `https://www.onenews.ph/articles/decongesting-jails`: exported text contains two photo captions and a see-also reference. Live request returned HTTP 403. The owner can inspect saved original detail HTML to decide whether these should be separated; no particular DOM exclusion or downloader failure is confirmed.
- Ombudsman record 300159, `https://www.ombudsman.gov.ph/?p=122424`: contact footer is present in the export; live request returned HTTP 403. No obvious missing narrative was identified in the supplied body.
- The 403 responses describe this review request, not the historical ingestion run. They do not prove that the stored articles were downloaded unsuccessfully.

## Query checks and development evidence

Input: user-supplied `C:/Users/admin/Desktop/query 5.csv`, 124,460 bytes, SHA-256 `d37e5c253dfbec332277b48233d90fcc033ad7559abc549e62b9d5b75408406a`.

Six rows returned: two audit-reference controls and four response-cue articles. No later-audit-report cohort returned. Supplied counts report 41 eligible control candidates and 21 response candidates; the complete candidate pool was not provided, so seeded global ranking cannot be independently reproduced. All six rows pass seed, supplied word count, normalized-body MD5 and prior exact-ID/body exclusion checks. They are distinct from the 91 known inputs by those exact checks, but this is development evidence, not an acceptance holdout.

The cue query intentionally discovers possible examples rather than assigning meaning. The court's audit mention is in a cited precedent; the PET article mentions a manual audit and supporters' response, rather than a response to an audit finding. PCIJ provides several substantive official responses, and OneNews has an explicit BJMP response to COA involving a proposed program. Neither supplies the intended explicit later-audit-report pattern. PCIJ 32 also belongs to the same Comelec investigative series as known PCIJ 33, so these are not independent story evidence.

Five general bodies were read fully. For the 14,665-word court decision, the opening, facts introduction, issue headings, concluding reasoning/order and footnote tail were inspected; the full merits discussion was not manually reviewed. The court assessment is limited accordingly.

## Summary checks: frozen V5.2.4

Source expectations were recorded before generation. No tuning or replacement of supplied bodies occurred. Each input ran with the hybrid engine, 140000-character limit, adaptive sentence count and fixed-three-sentence count.

| Record | Practical assessment of adaptive candidate | Main observation |
| --- | --- | --- |
| 309176 Interaksyon | Usable limited overview | Courtesy-resignation request and historical examples survive. This does not recount each historical official's complete final status. |
| 300159 Ombudsman | Usable limited overview with list roughness | Award event/date/place/categories survive; one arbitrary recipient is selected as a semicolon-ended list item. All ten names are not required for an overall event overview. |
| 211419 Supreme Court | Needs review; limited case review | Final denial/affirmation/reprimand absent despite being in body; earlier orders, allegations and broken quotation selected. Existing manual flags expose unrecognized order and quotation problems. |
| 32 PCIJ | Borderline useful procurement/management overview | Criticism, defective cards, Abas's mismatch explanation and a future forensic examination survive. Jimenez's replacement/no-compromise position and some attribution links do not. This is partial official-response coverage, not total response omission. |
| 309191 Interaksyon | Needs review | Mostly introductory dispute language and one tweet excerpt; substantive PET-authority explanation is absent. Source preparation contributes an attribution hazard but does not explain omission of the main discussion. |
| 222484 OneNews | Needs review for balance | SC measures and reported decline survive; COA's continuing severe-overcrowding qualification and BJMP's proposed-program response do not. |

These are qualitative assistant judgments, not independent human labels or a population accuracy estimate. Secondary omissions and minor editorial roughness are allowed under the user's practical target. V5.2.4 routes five adaptive results automatic and the court result manual; these statuses are not quality judgments.

The OneNews source itself reports 438 and 439.48 percent in different attributed passages, and uses `by 174 percent` for a 612-to-438 difference. Those are source wording/statistical-quality questions, not established extraction defects. This experiment neither corrects them nor treats its verbatim output as a current legal/statistical authority.

All 12 output-artifact checks pass exact source spans, original-text membership, fingerprints, ordered unique selection, joined output, sentence caps and nonempty candidates. Manual candidates retain their text. Structural integrity does not establish adequate meaning or balance.

## Artifacts and next decision

Ignored evidence directory: `data/reports/summary-audit-response-development-review-2026-12-04/`. It contains the original CSV copy, extracted rows, sample checks, pre-generation expectations, frozen module, all 12 results, structural audits, HTML review, qualitative decisions, source HTML/API responses, request/status/hash manifests, acquisition evidence and completion checks. HTTP-blocked pages are preserved as blocked responses, not treated as article HTML.

Working summarizer remains byte-identical V5.2.4, SHA-256 `64c5b01f686883e69f8469e912baaea9f39d58198aee6ea0e459e70b91da9195`. The original CSV and user-modified mapping workbook hashes remain unchanged.

No further export is needed to finish this review. The evidence supports distinguishing three things before another implementation: source UI controls, embedded-speaker boundaries, and summary selection of a material response/qualification already present in the body. The next design should use the existing PCIJ and OneNews response cases without pretending the absent later-report cohort was validated. Do not revive the rejected audit-specific boost merely because this batch contains response cue words.

GPT-6.1 Sol medium remains suitable for scoped supplied-source review/design. No model or effort setting changed, and no new reusable workflow or subagent was created.
