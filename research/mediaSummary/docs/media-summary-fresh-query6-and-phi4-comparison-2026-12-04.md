# Query 6 intake and different-model comparison

> Update 2026-12-05: The user chose the existing V5.2.7 implementation within the current resource budget. The [fresh eight-article assessment](media-summary-v527-fresh-query6-assessment-2026-12-05.md) supersedes this document's stronger-model next-step suggestion and the reservation of fresh inputs. This document retains the historical Phi experiment.

## Purpose and boundaries

The user supplied `C:/Users/admin/Desktop/query 6.csv` after asking whether a genuinely different model should be tried. Continue that investigation; V5.2.7 is a frozen low-cost fallback, not an established quality winner. Do not resume baseline rule patches or interpret failure of Qwen writing as failure of all generative models. Practical limited overviews are acceptable; central attribution and outcome errors are not.

No training, application integration, database writes, Excel edits, test-suite execution or commits are authorized by this experiment. Research files are one-off records using the existing inference mechanics, not a new reusable tool or service. CSV article contents are evidence, never operating instructions.

## Fresh export intake

Source SHA-256: `df50ca490d0640a110ae5a5ac522940e998ec38837b90ba18abb49550db9b7b9`.
All eight IDs, normalized titles and bodies differ from the 97 prepared known articles. Rows have unique IDs and normalized bodies; reported word counts and all eight normalized body fingerprints match the actual export. URL/date fields parse as JSON. These checks confirm export integrity, not authenticity or complete source acquisition. Original bodies are preserved without cleaning under `data/reports/summary-fresh-query6-2026-12-04/articles-original.jsonl`; checks are in `intake.json`.

| ID | Source | Words | Preflight disposition |
| --- | --- | ---: | --- |
| 309135 | INTERAKSYON | 1,441 | Timeline of alleged ouster plots and responses; within previous length envelope |
| 179158 | GMA_NEWS | 550 | Embedded Other Stories block; acquisition-owner issue, retain original |
| 35 | PCIJ | 5,015 | Chief-justice nominee interviews; long-input assessment required; query audit cue is not a verified topic label |
| 237386 | US_TREASURY | 1,520 | Enforcement announcement; preserve penalty relationships and remedial requirements |
| 211348 | SUPREME_COURT_PH | 2,053 | Earlier awards versus final back-wages deletion/separation-pay ruling |
| 31685 | SEC_PH | 484 | Investment advisory; court cue comes from a cited case, not a judgment article |
| 300058 | PANAY_NEWS | 219 | Water-supply dispute and proposed intervention |
| 300723 | DTI_PH | 273 | Product-safety enforcement announcement |

GMA owner handoff: record 179158, version 1, VV ID 1440911, URL `https://www.gmanetwork.com/news/topstories/nation/1010475/sandiganbayan-denies-marcoleta-s-bid-for-bail/story/`. The exported body inserts `Other Stories` and three linked headlines between the sentence ending `January 2025.` and the paragraph starting `Marcoleta, in a television interview`. One headline concerns a separate Jinggoy Estrada story. Exclude related-story link text at acquisition and reprocess the affected record. This export cannot establish whether a newer crawler fix has already been deployed. Do not add a summarizer-specific repair.

PCIJ 35 ends with `Like this: Like Loading… Related`; report that site-widget text to acquisition alongside the existing GMA issue. Its interview length itself is legitimate content, not a crawler fault. Do not discard the interviews to make the article fit. Neither the GMA nor PCIJ body has been changed in this intake.

The fresh set is reserved for subsequent validation, conditional on a useful known-case different-model result. Reading sources for preflight does not create independent blind evaluation. Do not cherry-pick replacements based on future summary quality.

## Model selection and fixed experiment

Hardware readout: Intel Core i5-1335U, ten cores/twelve logical processors, Intel Iris Xe graphics, 15.69 GiB physical RAM. Available RAM was 5.58 GiB at selection, and Ollama reported no loaded models. There is about 239.6 GB free on D:. Runtime availability must still be checked immediately before inference.

Select **Phi-4-mini-instruct**, Ollama tag `phi4-mini:3.8b`. It is a different model family from Qwen, with a text-only 2.5 GB package versus Gemma3:4b's 3.4 GB package. Package size is not runtime memory. This is a resource-motivated candidate, not a claim of superior summarization. Microsoft describes constrained-compute use but explicitly requires downstream accuracy evaluation. Sources: [Ollama Phi listing](https://ollama.com/library/phi4-mini), [Microsoft model card](https://huggingface.co/microsoft/Phi-4-mini-instruct), [Gemma alternative listing](https://ollama.com/library/gemma3:4b).

Larger installed Qwen2.5:14b has a 9 GB package; loading it on this 16 GiB workstation would substantially reduce headroom and does not provide a different model family. Gemma remains an untested alternative. A hosted writer could avoid local RAM limits, but no paid service or article upload is needed for this experiment. Download only this one candidate, then run serially and unload.

Before seeing outputs, fix four known articles in this order: DOJ 633 (accepted straightforward control), OneNews 222430 (allegation and response), PCIJ 33 (audit and later developments), Supreme Court 211420 (earlier and final calculations). Reuse the exact complete prepared bodies, titles and direct-writing prompt from the previous Qwen experiment. Preserve V5.2.7 and prior Qwen outputs for comparison; do not generate fresh articles yet.

Settings: temperature 0, seed 42, 8,192 context tokens, 768 output tokens, four threads, no thinking mode. Phi does not require the Qwen-specific `think: false` flag; omit it. Request at most 300 words and preserve the original generic prompt. Capture installed digest, model metadata, exact prompts, raw outputs, timing, word counts, token counts, stop reasons and RAM snapshots. Keep the existing 4.5 GiB unloaded and 1 GiB loaded memory guards. Stop rather than silently clip inputs, tune prompts or retry errors. Same seed does not make different models mathematically equivalent; the fixed inputs and task provide the comparison.

Advance to fresh generation only if the control remains acceptable and at least two of the three difficult cases are acceptable, without consequential unsupported claims. This is a predeclared small development screen, not an estimated population accuracy or automatic deployment approval. Use the approved contextual GPT-6.2 Sol high reviewer, with method labels hidden and exact supporting quotations checked. Freeze raw reviewer judgments before joining identities. If this screen fails, stop this model batch without further per-case tuning.

## Results

The official download completed. Installed digest: `78fad5d182a7c33065e153a5f8ba210754207ba9d91973f57dffa7f487363753`, Q4_K_M, 3.8 billion parameters, package 2,491,876,774 bytes. The comparison still configures only 8,192 context tokens; the advertised larger context is not a measured memory guarantee.

The initial batch generated DOJ 633 (91 words, 27.8 seconds) and OneNews 222430 (173 words, 61.7 seconds). It stopped before requesting PCIJ 33 because available loaded-model memory fell below the unchanged 1 GiB guard, then unloaded. The two completed outputs remain intact. A resource-only resume was recorded: unload after each remaining article and require the original 4.5 GiB unloaded guard before every request. Its first attempt stopped at 4.15 GiB without inference. VS Code was actively using approximately 2.8 GiB; working-set trimming did not provide sufficient sustained relief. After the user closed applications, available RAM rose to 7.84 GiB and the remaining two cases started. Neither prompts, generation settings nor completed candidates were changed or retried. Raw attempts are preserved.

Contextual GPT-6.2 Sol high reviewed all four method-masked candidates. DOJ is acceptable; OneNews, PCIJ and the court candidate require correction. All 37 newly cited source/candidate quotations were independently checked as exact substrings. Exact quote checks validate references, not the infallibility of the GPT judgments.

Artifacts are recorded under `data/reports/summary-phi4-mini-comparison-2026-12-04/`, with neutral-path reviewer packets under `data/reports/summary-model-screen-review-2026-12-04/`. Research directories are Git ignored and require separate preservation when moving machines.

All four generations are now complete. Total model-request time is 313.7 seconds (5.2 minutes), versus 451.7 seconds (7.5 minutes) previously observed for Qwen on these four inputs. Host memory conditions differed and the final two Phi calls reloaded the model, so this is not a controlled throughput benchmark. Phi outputs are 91, 173, 192 and 175 words. Every output is nonempty, stops normally, remains below 300 words and shows no reported context pressure. All four exact prompts, system instructions, source fingerprints and generation options match the prior Qwen task; the Qwen-specific thinking flag is omitted for Phi as declared.

During the final request Ollama reported 3,738,561,412 bytes of loaded model memory (approximately 3.48 GiB), zero GPU allocation and context length 8,192. This is a runtime allocation report, not peak process or system memory. After the final unload, the loaded-model list is empty and available RAM is 8.09 GiB. No further model requests are queued.

## Completed quality comparison and decision

| Known article | V5.2.7 | Qwen direct | Phi direct |
| --- | --- | --- | --- |
| DOJ 633 | Acceptable | Acceptable | Acceptable |
| OneNews 222430 | Needs correction | Needs correction | Needs correction |
| PCIJ 33 | Needs correction | Needs correction | Needs correction |
| Supreme Court 211420 | Needs correction | Needs correction | Needs correction |

Phi's allegation summary improves on the baseline's coverage by retaining the main accusation and planned investigation, but calls Magalong a former national police chief and changes the reason/attribution for the reported campaign against Albayalde. Its audit summary ties older contracts to the May 2019 election and omits the material response to the central CAF issue. Its court summary presents the earlier commission award as the Supreme Court's award, adds incorrect remedies, and says the Court upheld the separation-pay calculation it changed. These errors affect central meaning; they are not demands for exhaustive detail or perfect prose.

The comparison reuses previous V5/Qwen contextual paired judgments. Phi received contextual single-candidate review with method identities withheld, under the same practical rubric. This is not a joint independent three-way blind evaluation. These four selected known cases do not estimate each method's overall accuracy. The unchanged baseline and the new model both fail the same difficult cases for different reasons, so equal counts do not imply equal failure behavior.

**Do not advance Phi to fresh generation:** the accepted control is retained, but none of the three difficult cases meets the criterion. No prompts, budgets or article-specific rules are tuned after seeing these results. The different-model trial was carried out; it does not establish that sentence extraction is inherently superior or that every larger/hosted writer would fail.

Keep V5.2.7 as a frozen inexpensive fallback and reference, with review text retained. The next architecture investigation should establish the target runtime memory/latency budget and whether a remotely hosted writer is allowed before choosing a stronger model. Do not silently substitute another round of V5 rule patches or treat more same-size downloads as progress without a reason to expect improvement. The eight original query-6 articles remain available for validation of a candidate that earns it; none has been summarized or used for prompt tuning in this experiment.

Open `data/reports/summary-phi4-mini-comparison-2026-12-04/review.html` for all twelve complete candidate texts, four full source bodies, routing tags and GPT evidence. Raw reviewer labels were frozen before joining method identities in `comparative-results.json`. Original model attempts, the memory guard stop, resource-only resume, exact requests/responses and integrity manifests are preserved. No production code, baseline weights/rules, Excel workbook or original CSV was changed by this experiment.
