# Reproduction inventory and limitations

This document records what was located and preserved. It does not certify that every historical experiment can be rerun end-to-end. No inference or tests were run during packaging.

## Inputs

- Query 1: `data/reports/summary-context-holdout-2026-12-04/query-result-original.csv`, SHA-256 `80e7df6912258256958475e765a69d806402c82164e49ab15e4eb9ddf741157d`.
- Query 2: `data/reports/summary-essential-server-holdout-2026-12-04/query-result-original.csv`, SHA-256 `ec1c21e7cb77d5cfe557bc42f484e707b69790615485064b2e7b90a9305ad5ce`.
- Query 3: `data/reports/summary-ruling-attribution-holdout-2026-12-04/query-result-original.csv`, SHA-256 `535be7a1b6df6a22cda7fc02f8b24ffc957a5c61d5045acf93e52ace1aa5c806`.
- Query 5: `data/reports/summary-audit-response-development-review-2026-12-04/query-result-original.csv`, SHA-256 `d37e5c253dfbec332277b48233d90fcc033ad7559abc549e62b9d5b75408406a`, matching the acquisition report's original CSV fingerprint.
- Query 6: exact original CSV was not located in the focused search, which fingerprinted 31 CSV files in the Desktop, Downloads, Documents and research report locations. Its preserved article data is `data/reports/summary-fresh-query6-2026-12-04/articles-original.jsonl` and its recorded original CSV fingerprint is `df50ca490d0640a110ae5a5ac522940e998ec38837b90ba18abb49550db9b7b9`. JSONL is one JSON record per line; it is not the original CSV bytes.
- Original `sample_media_record.csv`: not found in the previous recovery or the focused search. The 48 recovered title/body pairs and provenance are in `data/reports/summarizer-rd-01a22bd5/migration-recovery-2026-12-04/`. The handoff records that only two bodies were checked against original inference-input fingerprints; do not treat all recovered text as an independently verified exact original.
- The V5.2.10 regression record lists two article files, both included: `summary-clean-input-final-assessment-2026-12-04/cleaned-articles.jsonl` for 97 records, and `summary-fresh-query6-2026-12-04/articles-original.jsonl` for eight. This confirms file presence, not a new execution or verification of every row.

## Model archive

The experimental Qwen 3.5 4B and Phi-4-mini weights are intentionally excluded from this branch and Git LFS. Research reports, settings, and the small original Ollama manifests under `models/manifests/` remain. A separate local, Git-ignored backup exists at `D:/cloned repos/python-components/data/reports/summary-model-archive/ollama-models/`; it is not included in the repository or available automatically on another machine. The local backup was verified against its component SHA-256 digests. Review the applicable licenses before any redistribution.

The expected model identifiers in the plans are Qwen `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04` and Phi `78fad5d182a7c33065e153a5f8ba210754207ba9d91973f57dffa7f487363753`. A model tag alone does not guarantee identical weights: verify the digest and availability before use. The backup restore procedure and inference have not been exercised during packaging. A different Ollama version or hardware can affect generation even with the same weights and settings.
## Code and environment

`versions/mediaSummarizer-v5210.py` is an unchanged snapshot of the current application implementation; its fingerprint `f3297c91b1dd9865bd0b251e18e79372ba2e02803e0b2f6933110ac636b244f1` matches the December 13 comparison. The comparison also requires V5.2.8 with fingerprint `5fa70d4bc17261462b5ee7f6494866694d6abac42ebdeb9956beda285caccb8b`; an independently matching snapshot has not been located. A focused search checked 68 local Python candidates and all reachable and reflog versions of the summarizer path, including LF and CRLF line endings. Do not substitute a different file based solely on its version label.

`environment/requirements-2026-12-04.txt` is the requirements file extracted unchanged from the preserved December 4 transfer archive. It describes project requirements, not a proven lock of the environment used in each run. `environment/pip-freeze-current.txt` records installed packages observed during packaging; the environment reported Python 3.11.9. It is a current observation, not proof of historical versions. The installed Ollama client reported 0.40.13 while the server was unavailable; its historical version is not established.

The Qwen and Phi direct-writing experiments retain `plan.json`, `articles.jsonl`, request/response evidence and the original scripts under their report folders. The scripts are historical one-offs: some rely on Windows APIs, hard-coded project-relative paths, an active Ollama server and memory guards, and use exclusive file creation, so existing output files prevent a direct rerun in place. Work from a separate copy, preserve inputs and outputs, and inspect the script and plan before execution. Other archived scripts assume the old project-root layout and may need an adapted runner. Adapting or creating Python code requires separate approval under project instructions.

Human or contextual GPT review is judgment-dependent and cannot be guaranteed to produce identical judgments. Identical inputs and weights also do not guarantee identical generated text across runtimes. The original 48-article CSV, original Query 6 CSV, verified V5.2.8 source, historical runtime lock, and a portable end-to-end runner remain open gaps. The saved evidence can still be inspected and traced without rerunning inference.
