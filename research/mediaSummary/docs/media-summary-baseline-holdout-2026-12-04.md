# V5.2.1 review on eight separately selected articles

## Decision

The repaired baseline is inexpensive, but this sample does not support treating
its automatic candidates as reliably acceptable standalone summaries. Two outputs
were usable as limited overviews; six needed review. These are assistant judgments
against the preserved sources, not independent human labels or an accuracy estimate.
Minor omissions were accepted. Missing the article's main answer, separating a
figure from its referent, or presenting a promotional fragment without its framing
was not accepted.

Keep the demonstrated input repairs and manual-review text retention. Do not
integrate Qwen or add a writing model on this evidence. No implementation was
changed during this evaluation, and no production processing was performed.

## Where this fits

Article extraction supplies title/body to the existing V5.2.1 extractive summarizer,
which selects source sentences. Post-processing stores candidate text and an
automatic status. `AUTO_CANDIDATE` means the existing structural checks passed;
it does not mean semantic quality was verified. `MANUAL_REVIEW` qualifies the text
without hiding an available candidate. The earlier service change retains that
text; this phase did not implement a frontend badge or regenerate stored rows.

The earlier eight-article Qwen experiment used known examples. This phase instead
evaluated the cheap baseline on articles outside the recovered 48-record sample.
It is a holdout in the limited sense that selection was fixed before these
summaries were generated, with no ranking or prompt tuning during this evaluation.

## Sample and reproducibility

Evidence directory: `data/reports/summary-baseline-holdout-2026-12-04/` (ignored).
`selection-plan.json` records the rule and its amendment before summary generation;
`selection-manifest.json` records candidate pools, exclusions and selected IDs.
`articles.jsonl` preserves bodies, metadata and SHA-256 fingerprints. SHA-256 is
a fingerprint for detecting changed file bytes, not a factual-quality check.

For each database source, inspect its newest 40 current, nondeleted records with
title/body. Exclude prior IDs, normalized titles and exact body fingerprints,
bodies below 80 words, and inputs above the existing 140,000-character limit.
Choose the eligible record with the lowest SHA-256 of
`2026-12-04-v521-holdout-1|source|record_id`. This fixes selection without looking
at generated summaries. ID exclusions are conservative because the current
database collection differs from the earlier export; near-duplicates and
paraphrases are not excluded by exact fingerprints.

The intended sources included ADB and PTV. Availability inspection found no eligible
ADB record under this rule and no current PTV records. Before generating any
summaries, the plan was amended to take the first seven eligible database sources
from the recorded priority list, adding Treasury and Interaksyon. The sole UK
record was eligible. This is a source-coverage convenience sample, not a random
sample of the production population. Missing/short/oversize input is outside its
scope; the exclusions must not be interpreted as successful summarization.

The eighth item was the first eligible item in GMA's nation RSS feed, using the
repaired configured extraction. The feed, original HTML, publication timestamp,
old extraction and new body are retained. The selection rule did not screen for
adverse news; ordinary notices and explanatory science are legitimate media inputs.

`source-review-expectations.json` records the important source information before
summary generation. `outputs.json` preserves complete results and source spans.
`run-manifest.json` records Python 3.11.9, code/configuration fingerprints, V5.2.1,
hybrid engine, adaptive sentence count (`sentences=0`) and the input limit.
`review.json` contains judgments and artifact checks; `review.html` contains every
summary, status, flag and full source body. This was one assistant review, without
a separate blinded reviewer or independent factual verification of source claims.

## Results

| Source / record | Practical judgment | Evidence and limitation |
| --- | --- | --- |
| DTI / 1192 | Needs review | Two percentage sentences start with “This” but omit the preceding totals: 40,855 permits and 27,947 complaints. The copied wording is exact, but the increases/decreases have no clear referent. Concrete enforcement orders survive. |
| SEC / 1100 | Needs review | Entity-specific Ponzi characterization and SEC nonregistration/no investment authority survive. A recruitment-plan payout line loses the preceding attribution/plan framing; public precaution is omitted. The promotional fragment is the central defect, rather than a requirement to copy every warning. |
| PCIJ / 1278 | Needs review | Family-power framing survives, but a five-candidate article is reduced largely to Binay children and one Roxas relative. No observed wrong-person assignment in the selected statements; the problem is materially skewed coverage. |
| UK / 1279 | Usable limited overview | Correctly describes recommendations and evidence-review method. Does not claim adopted policy. Omits the paper's substantive social-impact findings and evidence limitations; acceptable as a description of the paper, weak as a summary of its findings. |
| Ombudsman / 9720 | Needs review | Correct March 7 first-100 female/male walk-in offer. Omits the distinct March 8 female offer and 2024 framing, selecting promotional language instead. Those dates/conditions are central to a practical service notice. |
| Treasury / 19048 | Usable limited overview | Current designation and named people/roles survive; the earlier Afghan conviction remains a separate event. Omits two exchange houses and the asset-freeze/transaction-prohibition consequences. Suitable only for a brief main-event overview, not complete sanctions-entity coverage or compliance use. |
| Interaksyon / 9619 | Needs review | Keeps a tentative, weak, not-peer-reviewed cross-reactivity finding but omits the article's answer: broad vaccine protection seemed unlikely in the near future. Also loses the limitations/safety discussion. Does not assert established vaccine harm. This is comparison with a historical article, not current medical advice. |
| GMA / live-gma-1011699 | Needs review, already flagged | Keeps attributed discrepancy and 2023 figures, then ends inside Duterte's explanation. Omits her bank-information/corrected-entry explanation. Existing `UNBALANCED_QUOTE_EXCERPT` triggers `MANUAL_REVIEW`; nonempty candidate text remains available. |

Seven outputs were automatically `AUTO_CANDIDATE`, one `MANUAL_REVIEW`. Five of
the seven automatic candidates still needed review under the practical judgments
above. This gap is why automatic status must not be reported as factual approval.
The two limited overviews do not establish completeness for every downstream use.

All eight computations together took approximately 0.065 seconds, measured around
the summarizer calls only. Database/HTTP retrieval, Python startup and review time
are excluded. No Ollama inference, model download or GPU allocation was required.
This is one local run, not a throughput or production latency benchmark.

## What the extraction repair did prove

The new GMA page had one related-story widget. Removing exactly that widget text
from the old extraction gives the new body after whitespace normalization:
337 words became 291. Narrative after the widget remains, including Duterte's
later explanation. The quote/context defect therefore arises in selection, not
because the input repair deleted that later explanation. This adds a third
observed GMA article to the two earlier inspected layouts; it does not prove
compatibility with every GMA page layout.

Every output's body fingerprint matches the preserved input. Every selected
sentence matches its recorded source span after whitespace normalization, and
every summary equals the join of its selected sentences. All candidates contain
text. These artifact checks prove traceability, not completeness or coherent
context. No test suite was added, changed or run.

## Recommended next bounded experiment

The strongest demonstrated gap is selection of self-contained evidence. A copied
sentence can depend on its neighbor: “This hits a 10% average increase” needs the
preceding permit count. Merely increasing the number of selected sentences can
still miss that neighbor while increasing length and irrelevant material.

Before another model stage, evaluate a small change to the existing selection path:
select a context group when a chosen sentence requires neighboring material, or
skip that dependent sentence if its group cannot fit. A context group means the
smallest contiguous source passage needed for a reference or quotation to make
sense. The output must still use exact source spans and a bounded passage budget.
An initial scope could address explicit backward references and quotations; it
must not claim to solve broad article conclusions or five-profile balance.

The alternatives have concrete costs. More conservative review flags are cheaper
and reduce silent acceptance, but increase reviewer workload and cannot detect
every semantic omission. Longer extracts can retain context but weaken usefulness
and still require selection. Qwen adds substantial runtime and already missed
identities and relationships; a writer adds another opportunity for unsupported
claims. Generic source-independent mechanics belong in the existing summarizer,
not a separate source-specific engine. No new capability was implemented here.

Use the known examples for development, keep their original outputs, and select
a fresh evaluation set before judging a changed selector. These eight examples
become development evidence once used to design that change; repeating them
would be a regression comparison, not a new holdout. Define acceptable output by
the reader's task: main event plus usable context, rather than every name/figure.
Separately decide whether multi-profile articles need broader coverage or a clear
partial-highlights presentation. No evidence here supports an automatic guarantee.

## Workspace boundaries

Branch remains `feat/media-summary-quality-research`; no application code changed
in this phase. Database connections were read-only and closed with rollback.
No database write, backfill, production job, commit, push or deployment occurred.
The user's existing `mapping.xlsx` change remains untouched; its fingerprint is
`bfb4d4743a06a02a0755d25678ded12512dba0114989fa88eb3e55e7fdfc7736`.

For continuation, GPT-6.1 Sol at medium effort is a reasonable choice for the
context-selection design and semantic comparisons; escalate for difficult shared
ranking changes. This is a recommendation, not a model/settings change.
