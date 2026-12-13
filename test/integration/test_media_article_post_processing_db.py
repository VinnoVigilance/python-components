"""Real article pipeline acceptance, only in an empty dedicated test database.

Unlike rollback-only repository tests, this commits fixture/result transactions
and removes only the schemas it created. No processor or SQL calls are mocked.
The connection factory is redirected to TEST_DATABASE_URL for this process.
"""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path

import psycopg2
from psycopg2.extras import Json
import pytest

from intelligence.adverseStatus.predictor import AdverseNewsPredictor
from intelligence.summary.mediaSummarizer import VERSION
from pipelines import mediaPostProcessingPipeline as pipeline
from services.adverseMediaPostProcessPipeline import mediaPostProcessingService as service


pytestmark = [pytest.mark.integration, pytest.mark.db, pytest.mark.e2e]
DATABASE_NAME = "vinno_vigilance_article_acceptance_test"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/media/summary_server_acceptance.json"


@pytest.fixture
def article_database(test_database_url, monkeypatch):
    """Hold a session lock; refuse existing schemas before any DDL/DML."""
    owner = psycopg2.connect(test_database_url)
    created = False
    try:
        with owner.cursor() as cur:
            cur.execute("SELECT current_database(), pg_try_advisory_lock(802156610)")
            name, locked = cur.fetchone()
            if name != DATABASE_NAME or not locked:
                pytest.fail("Requires the dedicated empty article acceptance database, used exclusively")
            cur.execute("SELECT to_regnamespace('core'), to_regnamespace('delivery'), to_regnamespace('common')")
            if any(cur.fetchone()):
                pytest.fail("Refusing an existing schema: use an EMPTY disposable article acceptance database")
            # Minimal contract used by the production SQL, not a deployment migration.
            cur.execute("""
                CREATE SCHEMA common;
                CREATE SCHEMA core;
                CREATE SCHEMA delivery;
                CREATE TABLE common.lkup_media_source (id bigint PRIMARY KEY, name text NOT NULL);
                INSERT INTO common.lkup_media_source VALUES (1, 'ACCEPTANCE_FIXTURE');
                CREATE TABLE core.media_record (
                    id bigint PRIMARY KEY, vv_media_id bigint NOT NULL, version_no integer NOT NULL,
                    source_id bigint REFERENCES common.lkup_media_source(id),
                    media_payload jsonb NOT NULL, is_current boolean NOT NULL, change_type text
                );
                CREATE TABLE core.media_record_post_process (
                    id bigserial PRIMARY KEY, media_record_id bigint NOT NULL REFERENCES core.media_record(id),
                    vv_media_id bigint NOT NULL, media_version integer NOT NULL,
                    analysis_payload jsonb NOT NULL, processor_manifest jsonb NOT NULL,
                    post_process_hash text NOT NULL, from_date timestamptz NOT NULL,
                    to_date timestamptz, is_current boolean NOT NULL,
                    created_at timestamptz NOT NULL DEFAULT now()
                );
                CREATE UNIQUE INDEX one_active_article_analysis
                    ON core.media_record_post_process(vv_media_id) WHERE is_current;
                CREATE TABLE delivery.media_daily_delta_actions (
                    id bigint PRIMARY KEY, effective_date date NOT NULL, action text NOT NULL,
                    vv_media_id bigint NOT NULL, media_record_id bigint NOT NULL
                );
            """)
        owner.commit()
        created = True

        @contextmanager
        def connect():
            connection = psycopg2.connect(test_database_url)
            try:
                yield connection
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
            finally:
                connection.close()

        monkeypatch.setattr(pipeline, "get_db_connection", connect)
        monkeypatch.setattr(service, "get_db_connection", connect)
        yield connect
    finally:
        owner.rollback()
        if created:
            # Only this fixture's exclusively owned schemas in the exact test DB.
            with owner.cursor() as cur:
                cur.execute("DROP SCHEMA delivery CASCADE; DROP SCHEMA core CASCADE; DROP SCHEMA common CASCADE")
            owner.commit()
        owner.close()


def _insert(cur, row_id, stable_id, title, body, version=1):
    cur.execute("""INSERT INTO core.media_record
        (id,vv_media_id,version_no,source_id,media_payload,is_current,change_type)
        VALUES (%s,%s,%s,1,%s,true,'NEW')""",
        (row_id, stable_id, version, Json({"Content": {"Title": title, "BodyText": body}})))


def _state(connect):
    with connect() as conn, conn.cursor() as cur:
        cur.execute("""SELECT vv_media_id, media_record_id, media_version, analysis_payload,
                       processor_manifest FROM core.media_record_post_process WHERE is_current""")
        return {r[0]: r for r in cur.fetchall()}


def test_bounded_article_pipeline_server_lifecycle(article_database):
    connect = article_database
    reviewed = json.loads(FIXTURES.read_text(encoding="utf-8"))["articles"]
    reviewed = {a["id"]: a for a in reviewed}
    for a in reviewed.values():
        assert hashlib.sha256(a["body"].encode()).hexdigest() == a["input_sha256"]
    with connect() as conn, conn.cursor() as cur:
        _insert(cur, 1, 1, "Regulator warning", "The regulator warned investors about alleged fraud.")
        _insert(cur, 2, 2, "Review draft", 'The regulator said, “Alpha Company is not authorized to solicit investments.')
        for row_id, article_id in [(3, 211348), (4, 1100), (5, 31685)]:
            a = reviewed[article_id]
            _insert(cur, row_id, row_id, a["title"], a["body"])
        _insert(cur, 6, 6, "Long advisory", "The regulator warned investors that Alpha Company is not authorized to solicit investments. " * 1600)
        _insert(cur, 7, 7, "Missing body", None)

    first = pipeline.run_media_post_processing("initial", batch_size=3)
    assert first["status"] == "COMPLETED"
    assert first["counts"]["scanned"] == first["counts"]["inserted"] == 7
    assert first["counts"]["scored"] == 6
    state = _state(connect)
    assert len(state) == 7
    assert state[1][3]["summary"]["text"]
    for key in (2, 3, 6):
        assert state[key][3]["summary"]["status"] == "MANUAL_REVIEW"
        assert state[key][3]["summary"]["text"]
    assert "deleting the award for back wages" in state[3][3]["summary"]["text"]
    assert "separation pay" in state[3][3]["summary"]["text"]
    assert "RULING_CLOSURE_SPELLING_VARIANT" in state[3][4]["summarizer"]["flags"]
    for key in (4, 5):
        assert "OPERATIVE_RULING_UNRECOGNIZED" not in state[key][4]["summarizer"]["flags"]
    assert "LONG_INPUT_CHUNKED" in state[6][4]["summarizer"]["flags"]
    assert state[7][3]["summary"] == {"status": "MISSING_BODY", "text": None}
    assert state[7][3]["adversePrediction"]["status"] == "SKIPPED_MISSING_TEXT"
    for row in state.values():
        assert row[4]["summarizer"]["version"] == VERSION
        assert row[1] == row[0] and row[2] == 1
        assert row[4]["adverseNews"]["modelSha256"]

    repeat = pipeline.run_media_post_processing("reprocess", batch_size=3)
    assert repeat["counts"]["unchanged"] == 7
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM core.media_record_post_process")
        assert cur.fetchone()[0] == 7
        cur.execute("UPDATE core.media_record SET is_current=false WHERE id=1")
        _insert(cur, 100, 1, "Final outcome", "The court acquitted John Smith after reviewing the fraud allegations.", version=2)
        _insert(cur, 101, 8, "New warning", "The regulator warned investors about Beta Company.")
        cur.execute("UPDATE core.media_record SET is_current=false, change_type='DELETED' WHERE id=2")
        cur.execute("""INSERT INTO delivery.media_daily_delta_actions VALUES
            (1,CURRENT_DATE,'UPDATE',1,100),(2,CURRENT_DATE,'ADD',8,101),
            (3,CURRENT_DATE,'DELETE',2,2),(4,CURRENT_DATE,'UPDATE',999,3)""")
    incremental = pipeline.run_media_post_processing("incremental", batch_size=3)
    for key, expected in {"scanned": 4, "updated": 1, "inserted": 1, "deleted": 1, "invalid_reference": 1}.items():
        assert incremental["counts"][key] == expected
    state = _state(connect)
    assert 2 not in state and 8 in state
    assert state[1][1:3] == (100, 2)
    assert "acquitted" in state[1][3]["summary"]["text"]
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM core.media_record_post_process WHERE NOT is_current AND to_date IS NOT NULL")
        assert cur.fetchone()[0] == 2

    # Real preparation and save path: failure after expiry must roll it back.
    processor = service.MediaPostProcessingService(AdverseNewsPredictor())
    record = {"id": 100, "vv_media_id": 1, "version_no": 2,
              "media_payload": {"Content": {"Title": "Changed fixture", "BodyText": "The court convicted John Smith of fraud."}}}
    prepared = processor.prepare_batch([record])[0]
    with connect() as conn, conn.cursor() as cur:
        cur.execute("""ALTER TABLE core.media_record_post_process ADD CONSTRAINT reject_new_fixture
            CHECK (vv_media_id <> 1 OR NOT is_current OR
                   analysis_payload #>> '{summary,text}' NOT LIKE '%%convicted John Smith%%') NOT VALID""")
    with pytest.raises(psycopg2.errors.CheckViolation):
        processor.save_result(prepared)
    assert _state(connect)[1] == state[1]
    with connect() as conn, conn.cursor() as cur:
        cur.execute("ALTER TABLE core.media_record_post_process DROP CONSTRAINT reject_new_fixture")
        cur.execute("UPDATE core.media_record SET is_current=false WHERE id=100")
    assert processor.save_result(prepared)["action"] == "STALE"
