"""
Unit tests for transforms/preProcessingEngine.py

The preprocessing engine runs source-specific cleanups over parsed records
before mapping (merging split rows, detecting entity type from a name, deriving
ids, splitting combined fields, dropping incomplete rows). Most handlers are
pure record-in / record-out transforms, so we test them directly.

Handlers that read files from disk (enrich_atc_profile_data) are left for a
fixture-based test later.
"""

import pytest

from pipelines.watchlistConfigs import WATCHLIST_CONFIGS
from transforms.preProcessingEngine import PreProcessingEngine

pytestmark = pytest.mark.unit


@pytest.fixture()
def engine():
    return PreProcessingEngine()


@pytest.mark.parametrize("source", ["OFAC-SDN", "OFAC-NON-SDN"])
@pytest.mark.parametrize(
    ("authorities", "expected"),
    [
        ({"text": " Authority A "}, "Authority A"),
        (
            [{"text": "Authority A"}, {"text": " "}, {"id": "3"}, {"text": "Authority B"}],
            "Authority A; Authority B",
        ),
        ([], None),
        (None, None),
        ({"id": "authority-without-text"}, None),
        ({"text": 42}, None),
    ],
)
def test_ofac_preprocessing_joins_record_authorities(engine, source, authorities, expected):
    record = {} if authorities is None else {
        "legalAuthorities": {"legalAuthority": authorities}
    }

    result, = engine.preprocess([record], WATCHLIST_CONFIGS[source]["preprocessing"])

    if expected is None:
        assert "legalAuthoritiesText" not in result
    else:
        assert result["legalAuthoritiesText"] == expected
    if authorities is not None:
        assert result["legalAuthorities"] == {"legalAuthority": authorities}


@pytest.mark.parametrize("source", ["OFAC-SDN", "OFAC-NON-SDN"])
def test_ofac_declarative_preprocessing_keeps_authorities_specific_to_each_record(engine, source):
    records = [
        {"legalAuthorities": {"legalAuthority": [{"text": "Authority A"}]}},
        {"legalAuthorities": {"legalAuthority": {"text": "Authority B"}}},
        {},
    ]
    results = engine.preprocess(records, WATCHLIST_CONFIGS[source]["preprocessing"])
    assert [record.get("legalAuthoritiesText") for record in results] == [
        "Authority A", "Authority B", None,
    ]
    assert results[0]["legalAuthorities"] == {"legalAuthority": [{"text": "Authority A"}]}
    assert results[1]["legalAuthorities"] == {"legalAuthority": {"text": "Authority B"}}


def test_join_object_field_values_supports_other_source_layouts(engine):
    record = {"designations": {"instruments": [
        {"details": {"title": "Order A"}},
        {"details": {"title": "Order B"}},
    ]}}
    config = {
        "source_path": "designations.instruments",
        "value_path": "details.title",
        "target_field": "instrumentTitles",
        "separator": " / ",
    }

    result = engine.join_object_field_values(record, config)

    assert result["instrumentTitles"] == "Order A / Order B"


class TestDetectEntityType:
    def test_org_keyword_is_entity(self, engine):
        record = engine.detect_entity_type(
            {"name": "ACME TRADING LLC"}, {"input_field": "name"}
        )
        assert record["detected_entity_type"] == "Entity"

    def test_person_name_is_individual(self, engine):
        record = engine.detect_entity_type(
            {"name": "John Smith"}, {"input_field": "name"}
        )
        assert record["detected_entity_type"] == "Individual"

    def test_custom_output_field(self, engine):
        record = engine.detect_entity_type(
            {"n": "John Smith"},
            {"input_field": "n", "output_field": "kind"},
        )
        assert record["kind"] == "Individual"


class TestGenerateAtcUniqueId:
    def test_id_shape_and_determinism(self, engine):
        record = {"name": "Test Person", "atc_resolution_no": "Resolution No. 123"}
        first = engine.generate_atc_unique_id(dict(record), {})["unique_id"]
        second = engine.generate_atc_unique_id(dict(record), {})["unique_id"]

        assert first.startswith("ATC-123-")
        assert first == second  # deterministic for the same input

    def test_missing_resolution_becomes_unknown(self, engine):
        record = engine.generate_atc_unique_id(
            {"name": "X", "atc_resolution_no": "no number here"}, {}
        )
        assert record["unique_id"].startswith("ATC-UNKNOWN-")


class TestGenerateCompositeId:
    def test_bis_hyphenated_prefix_preserves_identity_fields(self, engine):
        from pipelines.watchlistConfigs import WATCHLIST_CONFIGS

        rules = WATCHLIST_CONFIGS["BIS_DPL"]["preprocessing"]
        raw = {"Name_and_Address": "Example Person, London", "Effective_Date": "01/02/2026"}

        def identity(record, preprocessing=rules):
            return engine.preprocess([dict(record)], preprocessing)[0]["source_record_id"]

        current = identity(raw)
        assert current.startswith("BIS-DPL-")
        assert identity(raw) == current
        for field, value in (("Name_and_Address", "Another Person, London"),
                             ("Effective_Date", "01/03/2026")):
            assert identity({**raw, field: value}) != current
        assert identity({**raw, "unrelated_field": "changed"}) == current

        from copy import deepcopy
        previous_rules = deepcopy(rules)
        previous_rules[0]["config"]["prefix"] = "BIS_DPL"
        previous = identity(raw, previous_rules)
        assert previous != current
        assert previous.removeprefix("BIS_DPL-") == current.removeprefix("BIS-DPL-")

    @pytest.mark.parametrize("config_key,raw,prefix", [
        ("SEC_US_PAUSE", {"detail_url": "https://example.test/alert"}, "SEC-US-PAUSE-"),
        ("SC_PH_INCUMBENT_JUSTICES", {"primary_name": "Example Justice"}, "SC-PH-JUSTICE-"),
    ])
    def test_source_rename_retains_existing_identity_prefix(self, engine, config_key, raw, prefix):
        from pipelines.watchlistConfigs import WATCHLIST_CONFIGS

        rules = [rule for rule in WATCHLIST_CONFIGS[config_key]["preprocessing"]
                 if rule["handler"] == "generate_composite_id"]
        result = engine.preprocess([dict(raw)], rules)[0]
        assert result["source_record_id"].startswith(prefix)

    def test_reads_nested_dotted_fields(self, engine):
        record = {
            "source_record_id": "aaron-durnell-williams",
            "list": {"name": "Aaron Durnell Williams"},
            "detail": {"date_of_birth": "June 04, 1980"},
        }
        config = {
            "fields": ["source_record_id", "list.name", "detail.date_of_birth"],
            "output_field": "source_record_id",
            "prefix": "US-MARSHALS",
        }
        out = engine.generate_composite_id(dict(record), config)

        assert out["source_record_id"].startswith("US-MARSHALS-")
        # 64-char sha256 hex digest after the prefix
        digest = out["source_record_id"][len("US-MARSHALS-"):]
        assert len(digest) == 64

    def test_deterministic_and_distinct(self, engine):
        config = {
            "fields": ["list.name"],
            "output_field": "id",
            "prefix": "X",
        }
        a = engine.generate_composite_id({"list": {"name": "Alice"}}, config)["id"]
        a2 = engine.generate_composite_id({"list": {"name": "Alice"}}, config)["id"]
        b = engine.generate_composite_id({"list": {"name": "Bob"}}, config)["id"]

        assert a == a2  # same input -> same id
        assert a != b   # different input -> different id

    def test_missing_nested_field_is_treated_as_empty(self, engine):
        config = {"fields": ["detail.missing"], "output_field": "id"}
        out = engine.generate_composite_id({"detail": {}}, config)
        # no prefix -> bare 64-char digest, computed over the empty value
        assert len(out["id"]) == 64


class TestSplitFieldRegex:
    PATTERN = r"(?P<from>.+?)\s*[-–—]\s*(?P<to>.+)$"

    def test_reads_nested_dotted_field(self, engine):
        record = {"list": {"date_of_sanction": "June 17, 2025 – December 16, 2026"}}
        out = engine.split_field_regex(
            dict(record),
            {
                "input_field": "list.date_of_sanction",
                "pattern": self.PATTERN,
                "outputs": {"from": "wb_sanction_from", "to": "wb_sanction_to"},
            },
        )
        assert out["wb_sanction_from"] == "June 17, 2025"
        assert out["wb_sanction_to"] == "December 16, 2026"

    def test_flat_field_still_works(self, engine):
        out = engine.split_field_regex(
            {"name": "66. VILLAR, CAMILLE"},
            {
                "input_field": "name",
                "pattern": r"^(?P<ballot>\d+)\.\s*(?P<rest>.+)$",
                "outputs": {"ballot": "ballot_number", "rest": "clean_name"},
            },
        )
        assert out["ballot_number"] == "66"
        assert out["clean_name"] == "VILLAR, CAMILLE"

    def test_no_match_yields_empty_outputs(self, engine):
        out = engine.split_field_regex(
            {"list": {"date_of_sanction": "Ongoing"}},
            {
                "input_field": "list.date_of_sanction",
                "pattern": self.PATTERN,
                "outputs": {"from": "wb_sanction_from", "to": "wb_sanction_to"},
            },
        )
        assert out["wb_sanction_from"] == ""
        assert out["wb_sanction_to"] == ""

    def test_missing_nested_field_is_empty(self, engine):
        out = engine.split_field_regex(
            {"list": {}},
            {
                "input_field": "list.date_of_sanction",
                "pattern": self.PATTERN,
                "outputs": {"from": "a", "to": "b"},
            },
        )
        assert out["a"] == ""
        assert out["b"] == ""


class TestExtractNameFromUrl:
    def test_extracts_slug(self, engine):
        record = engine.extract_name_from_url(
            {"detail_url": "https://example.com/profile/john-doe/"}, {}
        )
        assert record["extracted_name_from_url"] == "john-doe"

    def test_empty_url_gives_empty(self, engine):
        record = engine.extract_name_from_url({"detail_url": ""}, {})
        assert record["extracted_name_from_url"] == ""


class TestMergeDfatSplitRecords:
    def test_rows_sharing_a_reference_are_merged(self, engine):
        records = [
            {"Reference": "12", "Name of Individual or Entity": "John",
             "Name Type": "Primary", "Alias Strength": "Strong", "Type": "Individual"},
            {"Reference": "12a", "Name of Individual or Entity": "Johnny",
             "Name Type": "AKA", "Alias Strength": "Weak"},
        ]
        result = engine.merge_dfat_split_records(records, {})

        assert len(result) == 1
        assert result[0]["Reference"] == "12"
        assert len(result[0]["Names"]) == 2
        assert result[0]["Type"] == "Individual"


class TestFixEuVesselMultilineRows:
    def test_drops_rows_without_vessel_and_clears_ref_errors(self, engine):
        records = [
            {"Vessel name at designation time": "Ship A", "IMO number": "123",
             "Date of application": "#REF!",
             "Link to relevant EU Official Journal ": "x"},
            {"Vessel name at designation time": "", "IMO number": "456"},
        ]
        result = engine.fix_eu_vessel_multiline_rows(records, {})

        assert len(result) == 1
        assert result[0]["Date of application"] == ""  # #REF! cleared


class TestFilterMissingRequiredField:
    def test_drops_records_missing_the_field(self, engine):
        records = [{"id": "1"}, {"id": ""}, {"other": "x"}]
        result = engine.filter_missing_required_field(records, {"field": "id"})

        assert result == [{"id": "1"}]


class TestSplitAtcDateAndPlaceOfBirth:
    def test_splits_date_and_place(self, engine):
        record = {"detail": {"date_and_place_of_birth": "1980, Manila"}}
        result = engine.split_atc_date_and_place_of_birth(record, {})

        assert result["atc_birth_date"] == "1980"
        assert result["atc_birth_place"] == "Manila"

    def test_place_only_when_no_digits(self, engine):
        record = {"detail": {"date_and_place_of_birth": "Manila City"}}
        result = engine.split_atc_date_and_place_of_birth(record, {})

        assert result["atc_birth_date"] == ""
        assert result["atc_birth_place"] == "Manila City"


class TestSetConstantField:
    """set_constant_field stamps a fixed value into a field.

    Its job is to give a single-type list a routing type the source omits
    (e.g. GPPB / DMW records carry no type field, so we stamp
    ``entity_type = "Entity"`` before mapping). It fills only an empty field by
    default, so a value the source or an earlier step already set is preserved.
    """

    def test_sets_value_when_field_missing(self, engine):
        record = engine.set_constant_field(
            {"name": "ACME CORP"},
            {"output_field": "entity_type", "value": "Entity"},
        )
        assert record["entity_type"] == "Entity"

    def test_sets_value_when_field_blank(self, engine):
        record = engine.set_constant_field(
            {"entity_type": "   "},
            {"output_field": "entity_type", "value": "Entity"},
        )
        assert record["entity_type"] == "Entity"

    def test_does_not_overwrite_existing_value(self, engine):
        record = engine.set_constant_field(
            {"entity_type": "Individual"},
            {"output_field": "entity_type", "value": "Entity"},
        )
        assert record["entity_type"] == "Individual"

    def test_overwrite_true_replaces_existing(self, engine):
        record = engine.set_constant_field(
            {"entity_type": "Individual"},
            {"output_field": "entity_type", "value": "Entity", "overwrite": True},
        )
        assert record["entity_type"] == "Entity"

    def test_when_field_non_blank_stamps(self, engine):
        record = engine.set_constant_field(
            {"org_name": "Bremino Group"},
            {"output_field": "entity_type", "value": "Entity", "when_field": "org_name"},
        )
        assert record["entity_type"] == "Entity"

    def test_when_field_blank_or_missing_skips(self, engine):
        config = {"output_field": "entity_type", "value": "Entity", "when_field": "org_name"}
        assert "entity_type" not in engine.set_constant_field({"org_name": " "}, config)
        assert "entity_type" not in engine.set_constant_field({}, config)

    def test_when_pattern_must_match(self, engine):
        config = {
            "output_field": "entity_type",
            "value": "Vessel",
            "when_field": "imo",
            "when_pattern": r"^\d{7}$",
        }
        assert engine.set_constant_field({"imo": "7612448"}, config)["entity_type"] == "Vessel"
        assert "entity_type" not in engine.set_constant_field({"imo": "مجتبی خامنه‌ای"}, config)


class TestCanadaEntityTypeStamps:
    """Canada's config stamps Vessel / Entity / Individual from which columns are filled."""

    RULES = WATCHLIST_CONFIGS["CANADA_CONSOLIDATED_SANCTIONS"]["preprocessing"]
    IMO = "ShipIMONumber-NumeroOMIDuNavire"
    ENT = "EntityOrShip-EntiteOuNavire"

    def _types(self, records):
        base = {"Country-Pays": "Russia / Russie", "Schedule-Annexe": "1", "Item-NumeroDarticle": "1"}
        processed = PreProcessingEngine().preprocess([{**base, **r} for r in records], self.RULES)
        return [r["entity_type"] for r in processed]

    def test_types_from_filled_columns(self):
        assert self._types([
            {"GivenName-Prenom": "Dmitry", "LastName-NomDeFamille": "Balaba"},
            {self.ENT: "Bremino Group"},
            {self.ENT: "Balitiyskiy III", self.IMO: "7612448"},
            {"LastName-NomDeFamille": "Davoud Moazami", self.IMO: "مجتبی خامنه‌ای"},
        ]) == ["Individual", "Entity", "Vessel", "Individual"]


class TestDisambiguateDuplicateKeys:
    CONFIG = {
        "key_fields": ["country", "position"],
        "base_field": "position",
        "tiebreak_fields": ["name"],
        "output_field": "seat_key",
    }

    def test_unique_key_keeps_base_value(self, engine):
        records = engine.disambiguate_duplicate_keys(
            [{"country": "Turkey", "position": "President", "name": "A"}],
            self.CONFIG,
        )
        assert records[0]["seat_key"] == "President"

    def test_repeated_key_appends_tiebreak(self, engine):
        records = engine.disambiguate_duplicate_keys(
            [
                {"country": "Turkey", "position": "Min. of State", "name": "Bal, Faruk"},
                {"country": "TURKEY ", "position": "min. of state", "name": "Cay, A"},
                {"country": "Greece", "position": "Min. of State", "name": "X"},
            ],
            self.CONFIG,
        )
        assert [r["seat_key"] for r in records] == [
            "Min. of State|Bal, Faruk",
            "min. of state|Cay, A",
            "Min. of State",
        ]

    def test_nested_paths_multiple_tiebreaks_and_separator(self, engine):
        records = engine.disambiguate_duplicate_keys(
            [
                {"p": {"name": "John Smith"}, "dob": "1970", "nat": "US"},
                {"p": {"name": "John Smith"}, "dob": "1982", "nat": "UK"},
            ],
            {
                "key_fields": ["p.name"],
                "base_field": "p.name",
                "tiebreak_fields": ["dob", "nat"],
                "output_field": "uid_basis",
                "separator": "#",
            },
        )
        assert [r["uid_basis"] for r in records] == [
            "John Smith#1970#US",
            "John Smith#1982#UK",
        ]


class TestPreprocessOrchestrator:
    def test_runs_record_level_handler(self, engine):
        rules = [{
            "handler": "extract_name_from_url",
            "level": "record",
            "config": {"input_field": "detail_url", "output_field": "slug"},
        }]
        result = engine.preprocess([{"detail_url": "https://x.com/a/abc"}], rules)

        assert result[0]["slug"] == "abc"

    def test_unknown_handler_raises(self, engine):
        with pytest.raises(ValueError, match="handler"):
            engine.preprocess([{}], [{"handler": "does_not_exist", "level": "record"}])

    def test_no_rules_returns_records_unchanged(self, engine):
        records = [{"a": 1}]
        assert engine.preprocess(records, []) == records


def test_dfat_merge_preserves_distinct_designation_pairs(engine):
    rows = [
        {"Reference": f"123{suffix}", "Committees": committee,
         "Instrument of Designation": instrument}
        for suffix, committee, instrument in [
            ("a", "Committee A", "Instrument X"),
            ("b", "Committee A", "Instrument Y"),
            ("c", "Committee A", "Instrument X"),
            ("d", "N/A", None),
        ]
    ]

    merged = engine.merge_dfat_split_records(
        rows, {"designations_field": "ProgrammeDesignations"}
    )

    assert len(merged) == 1
    assert merged[0]["ProgrammeDesignations"] == [
        {"Committees": "Committee A", "instrument": "Instrument X"},
        {"Committees": "Committee A", "instrument": "Instrument Y"},
    ]
