# Summary V5.2.10: bounded CI acceptance

## Scope

Use the existing GitHub Actions unit and PostgreSQL jobs. No server configuration is required for this CI scope. Deployment remains outside this CI acceptance scope.

Unit shards remain independent of databases and live internet. The database job runs the article acceptance test separately against an empty disposable database named `vinno_vigilance_article_acceptance_test`, after fetching only the required adverse-classifier model through Git LFS. The shared-schema test step excludes this test to avoid fixture collisions.

## What the test verifies

`test/integration/test_media_article_post_processing_db.py` runs the production article pipeline, service, repository, summarizer and real adverse classifier with real PostgreSQL reads, writes, commits and rollbacks. It uses **batch size 3** throughout; this does not change the production default.

Seven initial fixtures cover ordinary text, a nonempty manual-review draft, the reviewed court decision, both SEC advisories, an input exceeding 140,000 characters and missing body text. Three reviewed cleaned articles are preserved in `test/fixtures/media/summary_server_acceptance.json` with provenance and fingerprints.

The test checks:

- Saved summary text, routing status, review flags and algorithm metadata.
- The court's final ruling and absence of the two SEC false alarms.
- Nonempty manual-review output for oversized input; explicit null output for missing input.
- Unchanged reruns without duplicate history.
- Incremental ADD, UPDATE and DELETE, including an eighth article.
- Invalid references, stale source versions and rollback after a database-rejected write.

Only the connection factory is redirected to the dedicated test database. SQL, scoring and transaction behavior are real. The test rejects pre-existing `core`, `delivery` or `common` schemas, obtains an advisory lock, and removes only its own fixture schemas. A failed process can leave schemas behind; retry using a fresh empty test database.

## Running and evidence

GitHub Actions provisions the database and supplies `TEST_DATABASE_URL`. It runs:

```bash
pytest -m db test/integration/test_media_article_post_processing_db.py -q --junitxml=article-acceptance.xml
```

The workflow uploads the report as `article-acceptance-results`. Without `TEST_DATABASE_URL`, the test intentionally skips; a skip is not acceptance evidence.

Final commit validation on 2026-12-13 passed **51 checks recorded in JUnit**: 50 unit cases plus the real PostgreSQL lifecycle test, with zero failures or skips. Tests ran in an isolated snapshot of the exact proposed commit contents, using the original staging pipeline and only the approved service retention change. This verifies independence from unrelated working-tree logging changes. The temporary PostgreSQL instance was stopped afterwards. Local JUnit evidence is saved alongside the validation snapshot under outputs/summary-commit-validation-*/acceptance-commits.xml; it is not included in the commits.

The separate saved 105-article comparison found 104 unchanged outputs versus V5.2.8 and the intended court improvement in the remaining article. This is summary-quality evidence, separate from pipeline integration coverage.

Workflow YAML was checked locally. GitHub CI itself remains pending until the changes are pushed. Local execution used Python 3.11.9 and PostgreSQL 18; CI uses Python 3.12 and PostgreSQL 16.

## Coverage boundary

This is backend pipeline and persistence acceptance using a minimal schema contract for the production repository. It does not exercise acquisition/preparation workbooks, full deployment migrations, the deployed connection pool, external scheduler or application UI. It therefore does not establish that a deployed scheduler invokes the pipeline. Those are separate deployment checks, not prerequisites for preparing this requested CI change.

Summary extraction remains imperfect. Automatic status is not factual approval; manual-review drafts retain their text and label.
