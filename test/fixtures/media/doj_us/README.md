# DOJ US source snapshots

Captured from public DOJ pages on December 6, 2026. These are reduced HTML
snapshots, not invented article layouts. Article snapshots retain the original
press-release container, body, date, publishing office, components, and release
number. Global navigation, scripts, styles, related content, and share controls
were removed. The modification-time meta tag and page language are retained.
Listing snapshots retain the real heading, listing entries (including excluded
content types), and pagination navigation. They support offline regression
checks; they do not prove current website accessibility or browser behavior.

| Fixture | Original URL |
| --- | --- |
| new-jersey.html | https://www.justice.gov/usao-nj/pr/new-york-woman-sentenced-fraudulently-obtaining-more-1000000 |
| justice-manual.html | https://www.justice.gov/opa/pr/doj-revises-justice-manual-strengthen-false-claims-act-enforcement |
| ohio-partnership.html | https://www.justice.gov/opa/pr/fraud-division-announces-federal-state-partnership-ohio-prosecute-fraud |
| oregon-fraud.html | https://www.justice.gov/opa/pr/oregon-payment-processing-broker-sentenced-14-million-dollar-wire-fraud-scheme |
| listing-first.html | https://www.justice.gov/fraud/fraud-enforcement-news |
| listing-page-3.html | https://www.justice.gov/fraud/fraud-enforcement-news?page=3 |
| listing-last.html | https://www.justice.gov/fraud/fraud-enforcement-news?page=209 |

The adjacent `DOJ_US_FRAUD_ENFORCEMENT_NEWS_extracted_sample.jsonl` contains the
New Jersey and Justice Manual extracted records for the existing source golden
suite. Golden tests pin expected output values to detect accidental changes.
Article mapping tests read the real rule workbooks without writing to them.

Run the focused checks from the repository root with its virtual environment:

```powershell
$env:PATH = "$(Resolve-Path .\vv-env\Scripts);$env:PATH"
rtk pytest test/unit/adverseMedia/ingestion/test_dojUsFraudEnforcementNews.py -q
rtk pytest test/unit/adverseMedia/pipeline/test_media_source_golden.py -q -k 'DOJ_US or samples_and_golden'
```

Browser and attachment tests replace network operations with controlled fake
responses. PDF checks cover link selection, download failure handling, and
attachment manifests; they do not verify a live DOJ PDF or OCR.
