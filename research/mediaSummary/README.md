# Media summary research

This is a research snapshot of work on source-linked media article summaries. Start with `docs/media-summarizer-quality.md`, then the specific assessments below. Historical reports record decisions and observations at the time; later work does not retroactively make earlier samples independent validation.

## Flow and purpose

Article title and body -> existing post-processing summarizer -> selected, source-linked candidate and routing information -> human review. The V5 approach is extractive: it selects sentences from the source. A candidate can faithfully copy sentences and still omit the final outcome or misattribute a statement. `AUTO_CANDIDATE` is a structural routing result, not a finding that the meaning has been verified. A contextual GPT assessment in these files is not an independent human gold standard.

## Start here

- `docs/media-summarizer-quality.md`: goal, rubric, historical development and model comparisons. Its top-level latest-version statement is historical; it does not include all later work.
- `docs/media-summary-v527-fresh-query6-assessment-2026-12-05.md`: eight-article contextual review; 2 acceptable, 2 borderline and 4 needing correction. This is not a population accuracy measurement.
- `data/reports/summary-v528-v5210-regression-2026-12-13/assessment.md`: V5.2.10 comparison on 105 previously reviewed inputs; this is regression evidence, not unseen validation.
- `data/reports/summary-long-input-2026-12-13/assessment.md`: three long-input examples and limitations.
- `docs/media-summary-direct-model-comparison-2026-12-04.md` and `docs/media-summary-fresh-query6-and-phi4-comparison-2026-12-04.md`: Qwen and Phi comparisons, settings, findings, and limitations.
- `docs/agent-handoffs/summary-model-continuation-2026-12-04.md`: historical context; file paths, instructions, and status are snapshots and must not be treated as current authorization.

## Folder map and provenance

`docs/` contains the original summary reports and SQL queries together so their relative links to each other remain valid. `data/reports/` retains the original experiment-directory names and non-Python artifacts: inputs, outputs, review packets, manifests, HTML reviews and related files. Historical paths in the reports such as `data/reports/...` refer to paths relative to this `research/mediaSummary/` folder, not necessarily the root of this checkout. Individual reports may also refer to external files, other project docs, or local absolute paths that are not in this snapshot. `SHA256SUMS.csv` records package files and their SHA-256 fingerprints; a fingerprint identifies exact bytes, not their correctness or permission to share.

The data may include full published articles, generated summaries, article IDs, raw responses, and review material. Review content, privacy, source terms, and access permissions before committing, pushing or sharing. The package is a working copy; inclusion here is not a determination that every item is suitable for publication. No original research files were deleted.

## Models and reproducibility

The V5.2.5 extractive approach is documented as rule based, with no learned parameters to train. Research also used `qwen3.5:4b` (reported digest `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`) and `phi4-mini:3.8b` (reported digest `78fad5d182a7c33065e153a5f8ba210754207ba9d91973f57dffa7f487363753`) through Ollama. Those are separate experimental language models, not model weights required by the V5 extractive implementation. Their comparison reports include generation settings and limitations. The research model weights are excluded from this branch and Git LFS. Their manifests and reported identifiers are preserved; a separate local archive remains on D:. See `REPRODUCIBILITY.md` for details and limitations. Do not infer that downloading a tag later reproduces the same weights without checking its digest and license.

This snapshot preserves evidence, not a complete reproducible environment. Historical source snapshots and experiment scripts are preserved unchanged in their original relative `data/reports/` locations. `PYTHON-SOURCE-INVENTORY.csv` records their original locations and fingerprints. Some references also point outside this package, including missing original CSV exports. See `REPRODUCIBILITY.md` for the input inventory and remaining gaps. The `summary-branch-transfer-2026-12-04` backup directory was excluded because it is a workspace transfer backup, not an experiment. Excel files are excluded under project instructions. Do not interpret a historical report of tests as tests run during packaging.

## Status and boundaries

This package was prepared on the existing research branch in a separate checkout. It does not merge implementation changes, install models, validate their performance, authorize deployment, update Excel files, or publish research. Consult the original reports for their actual sample sizes, conditions and limitations. Application changes remain in their original working tree.
