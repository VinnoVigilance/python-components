"""Exercise dataset-code lookups against PostgreSQL, not a mocked cursor.

The committed CI schema contains the watchlist lookup but not the media lookup.
For media, create a minimal table matching the columns in the supplied export;
this validates the query, not the complete production media schema. All changes
are rolled back by the shared database fixture.
"""

import psycopg2.errors
import pytest

from repositories import watchlistFileRepository
from repositories.adverseMedia import mediaRepository


pytestmark = [pytest.mark.integration, pytest.mark.db]


@pytest.fixture(params=["watchlist", "media"])
def lookup_dataset(db_cursor, request):
    """Insert a dataset and return its code, IDs, table, and lookup function."""
    code = "TEST_DATASET_CODE_LOOKUP"
    if request.param == "watchlist":
        db_cursor.execute(
            "INSERT INTO common.lkup_source (name) VALUES (%s) RETURNING id",
            ("Dataset lookup test source",),
        )
        source_id = db_cursor.fetchone()[0]
        db_cursor.execute(
            """INSERT INTO common.lkup_source_list_type (source_id, name, code)
               VALUES (%s, %s, %s) RETURNING id""",
            (source_id, "Dataset lookup test label", code),
        )
        dataset_id = db_cursor.fetchone()[0]
        return {
            "code": code,
            "ids": {"list_type_id": dataset_id, "source_id": source_id},
            "lookup": watchlistFileRepository.find_list_type_by_code,
            "table": "common.lkup_source_list_type",
            "source_table": "common.lkup_source",
        }

    # The CI snapshot has no media lookup; this is a minimal test contract,
    # not a migration or a copy of the complete production table.
    db_cursor.execute("SELECT to_regclass(%s)", ("common.lkup_media_dataset",))
    if db_cursor.fetchone()[0] is not None:
        pytest.skip("Media lookup contract test requires the CI snapshot without a media table")
    db_cursor.execute("""CREATE TABLE common.lkup_media_dataset (
        id bigint PRIMARY KEY, source_id bigint, name text NOT NULL,
        code text UNIQUE NOT NULL
    )""")
    db_cursor.execute(
        """INSERT INTO common.lkup_media_dataset (id, source_id, name, code)
           VALUES (%s, %s, %s, %s)""",
        (987654321, 987654322, "Dataset lookup test label", code),
    )
    return {
        "code": code,
        "ids": {"dataset_id": 987654321, "source_id": 987654322},
        "lookup": mediaRepository.find_media_dataset_by_code,
        "table": "common.lkup_media_dataset",
        "source_table": None,
    }


def test_lookup_returns_database_ids_and_ignores_changed_labels(db_cursor, lookup_dataset):
    dataset = lookup_dataset
    assert dataset["lookup"](db_cursor, dataset["code"]) == dataset["ids"]

    db_cursor.execute(
        f"UPDATE {dataset['table']} SET name = %s WHERE code = %s",
        ("Renamed dataset label", dataset["code"]),
    )
    if dataset["source_table"]:
        db_cursor.execute(
            "UPDATE common.lkup_source SET name = %s WHERE id = %s",
            ("Renamed source label", dataset["ids"]["source_id"]),
        )

    assert dataset["lookup"](db_cursor, dataset["code"]) == dataset["ids"]


def test_lookup_rejects_an_unknown_code(db_cursor, lookup_dataset):
    with pytest.raises(ValueError, match="No .* dataset found for code"):
        lookup_dataset["lookup"](db_cursor, "TEST_DATASET_CODE_NOT_PRESENT")


def test_watchlist_database_rejects_duplicate_codes(db_cursor, lookup_dataset):
    if lookup_dataset["source_table"] is None:
        pytest.skip("The synthetic media table does not prove production constraints")
    with pytest.raises(psycopg2.errors.UniqueViolation):
        db_cursor.execute(
            """INSERT INTO common.lkup_source_list_type (source_id, name, code)
               VALUES (%s, %s, %s)""",
            (lookup_dataset["ids"]["source_id"], "Another label", lookup_dataset["code"]),
        )
