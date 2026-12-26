"""
Unit tests for transforms/fieldMapper.py

The field mapper turns a raw source record into the canonical schema, driven by
a list of Rule objects. Because a MappingEngine is built from Rule objects
directly, we can test the whole mapping end-to-end WITHOUT the mapping.xlsx
file -- we hand-build a few rules and check the output.

We also test the small pure helpers (JsonPath, unquote, entity-type detection,
placeholder handling) that the engine relies on.
"""

import pytest

from transforms.fieldMapper import (
    ConcatPathHandler,
    ConstantHandler,
    JsonPath,
    MappingEngine,
    Rule,
    coerce_to_field_type,
    default_value,
    detect_entity_type,
    drop_placeholder,
    normalize_bool,
    scrub_na_placeholders,
    strip_anchor_prefix,
    unquote,
    values_equal,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("entity_type", ["Individual", "Entity"])
def test_mapped_comment_fields_match_strict_search_schema(entity_type):
    from pathlib import Path
    import yaml

    schema_file = Path(__file__).resolve().parents[3] / "config" / "searchSchemas" / "watchlist.yaml"
    schema = yaml.safe_load(schema_file.read_text())
    comment_schema = schema["mapping"]["properties"]["payload"]["properties"]["Comments"]
    mapper = MappingEngine([
        Rule(entity_type, "Comments[].Type", "string", "comments", "constant", '"Additional Info"'),
        Rule(entity_type, "Comments[].Text", "string", "comments", "path", "source_note"),
    ])
    result = mapper.map_record({"entity_type": entity_type, "source_note": "Directory context"})
    assert result["Comments"] == [{"Type": "Additional Info", "Text": "Directory context"}]
    assert schema["mapping"]["properties"]["payload"]["dynamic"] == "strict"
    assert comment_schema["type"] == "nested"
    for comment in result["Comments"]:
        assert set(comment) <= set(comment_schema["properties"])
    assert comment_schema["properties"]["Type"]["type"] == "keyword"
    assert comment_schema["properties"]["Text"]["type"] == "text"


class TestConcatPathLabels:
    def _join(self, expression, item):
        rule = Rule("Individual", "Identifiers[].Note", "string",
                    "identifiers", "concat_path", expression)
        return ConcatPathHandler().handle(rule, {}, item=item)

    @pytest.mark.parametrize("empty", [None, "", "  ", [], {}, "N/A"])
    def test_empty_paths_do_not_emit_literal_labels(self, empty):
        assert self._join(
            '"Citizenship:"|citizenship_id|"Place of issue:"|place_of_issue',
            {"citizenship_id": empty},
        ) == ""

    def test_populated_paths_keep_literal_order(self):
        assert self._join(
            '"Citizenship:"|citizenship_id|"Place of issue:"|place_of_issue',
            {"citizenship_id": "SD", "place_of_issue": "Khartoum"},
        ) == "Citizenship: SD Place of issue: Khartoum"

    def test_partial_data_keeps_existing_literal_behavior(self):
        assert self._join(
            '"Citizenship:"|citizenship_id|"Place of issue:"|place_of_issue',
            {"citizenship_id": "SD"},
        ) == "Citizenship: SD Place of issue:"

    @pytest.mark.parametrize("value", [0, False, "NA"])
    def test_real_values_are_not_treated_as_empty(self, value):
        assert self._join('"Value:"|value', {"value": value}) == f"Value: {value}"

    def test_literal_only_expression_is_unchanged(self):
        assert self._join('"Known"|"reference"', {}) == "Known reference"

    def test_optional_groups_only_include_labels_with_values(self):
        expression = '("Programme description:"|description)|("Authority:"|authority)'
        assert self._join(expression, {"authority": "Act 2020"}) == "Authority: Act 2020"
        assert self._join(expression, {"description": "Sanctions", "authority": "Act 2020"}) == (
            "Programme description: Sanctions Authority: Act 2020"
        )

    def test_item_fallback_accepts_scalar_but_not_object(self):
        assert self._join("$item", "Act 2020") == "Act 2020"
        assert self._join("$item", {"description": "Sanctions"}) == ""


@pytest.mark.parametrize("value", ["Official", '"Official"', "PEP", '"PEP"'])
def test_constant_handler_accepts_quoted_and_unquoted_values(value):
    rule = Rule("Individual", "Sources[].SourceType", "string",
                "sources", "constant", value)
    assert ConstantHandler().handle(rule, {}) == value.strip('"')


class TestJsonPath:
    def test_split_ignores_blank_segments(self):
        assert JsonPath.split("a.b.c") == ["a", "b", "c"]
        assert JsonPath.split("a..b") == ["a", "b"]
        assert JsonPath.split("") == []

    def test_get_nested_value(self):
        data = {"a": {"b": "x"}}
        assert JsonPath.get(data, "a.b") == "x"

    def test_get_missing_is_none(self):
        assert JsonPath.get({"a": 1}, "a.b.c") is None

    def test_get_all_expands_list_segments(self):
        data = {"names": [{"full": "A"}, {"full": "B"}]}
        assert JsonPath.get_all(data, "names[].full") == ["A", "B"]

    def test_set_creates_nested_dicts(self):
        data = {}
        JsonPath.set(data, "a.b", "x")
        assert data == {"a": {"b": "x"}}

    def test_set_strips_list_markers(self):
        data = {}
        JsonPath.set(data, "a[].b", "x")
        assert data == {"a": {"b": "x"}}


class TestSmallHelpers:
    def test_unquote(self):
        assert unquote('"hi"') == "hi"
        assert unquote("hi") == "hi"
        assert unquote(None) == ""

    def test_normalize_bool(self):
        assert normalize_bool(True) == "true"
        assert normalize_bool(False) == "false"
        assert normalize_bool("  YES ") == "yes"

    def test_values_equal_across_types(self):
        assert values_equal(True, "true") is True
        assert values_equal("A", "a") is True
        assert values_equal("x", "y") is False

    def test_default_value_by_type(self):
        assert default_value("object") == {}
        assert default_value("array") == []
        assert default_value("json") is None
        assert default_value("string") == ""

    def test_drop_placeholder_turns_nothing_words_into_none(self):
        assert drop_placeholder("N/A") is None
        assert drop_placeholder("UNKNOWN") is None
        assert drop_placeholder("Baghdad") == "Baghdad"
        assert drop_placeholder(123) == 123

    def test_drop_placeholder_keeps_namibia_country_code(self):
        # "NA" is Namibia's ISO code, a real value -- it must NOT be dropped.
        assert drop_placeholder("NA") == "NA"

    def test_coerce_to_field_type_collapses_list_for_scalar(self):
        # A scalar field must never hold a list (the UN DateUpdated fix). We keep
        # the LAST non-empty value: for a "last updated" field the values arrive
        # in chronological order, so the last one is the most recent.
        assert coerce_to_field_type(["2016-10-13", "2020-11-02"], "string") == "2020-11-02"
        assert coerce_to_field_type(["x", ""], "string") == "x"  # last non-empty
        assert coerce_to_field_type(["", "x"], "string") == "x"
        assert coerce_to_field_type("single", "string") == "single"

    def test_coerce_to_field_type_leaves_arrays_untouched(self):
        assert coerce_to_field_type(["a", "b"], "array") == ["a", "b"]

    def test_scrub_na_keeps_it_in_name_and_country_fields(self):
        record = {
            "Names": [{"Name": "NA"}],           # name fragment -> keep
            "Countries": [{"Country": "NA"}],    # Namibia -> keep
            "Nationalities": [{"Country": "NA"}],
        }
        result = scrub_na_placeholders(record)
        assert result["Names"][0]["Name"] == "NA"
        assert result["Countries"][0]["Country"] == "NA"
        assert result["Nationalities"][0]["Country"] == "NA"

    def test_scrub_na_drops_it_elsewhere(self):
        record = {
            "Programs": [{"Program": "NA"}],     # "not available" -> drop
            "Gender": "NA",
        }
        result = scrub_na_placeholders(record)
        assert result["Programs"][0]["Program"] == ""
        assert result["Gender"] == ""

    def test_scrub_na_keeps_nested_search_tokens_under_names(self):
        # Anything nested under a name-like key stays safe.
        record = {"Names": [{"Search_Tokens": ["na", "wang"]}]}
        result = scrub_na_placeholders(record)
        assert result["Names"][0]["Search_Tokens"] == ["na", "wang"]

    def test_strip_anchor_prefix(self):
        assert strip_anchor_prefix("names[].full", "names[]") == "full"
        assert strip_anchor_prefix("names[]", "names[]") == ""
        assert strip_anchor_prefix("other", "names[]") == "other"


class TestDetectEntityType:
    def test_individual(self):
        assert detect_entity_type({"entity_type": "individual"}) == "Individual"

    def test_entity_synonyms(self):
        assert detect_entity_type({"entity_type": "organization"}) == "Entity"

    def test_vessel_by_type_field(self):
        assert detect_entity_type({"Type": "vessel"}) == "Vessel"

    def test_vessel_inferred_from_imo(self):
        assert detect_entity_type({"IMO number": "1234567"}) == "Vessel"

    @pytest.mark.parametrize("record", [
        {"entity_type": "Aircraft"},
        {"generalInfo": {"entityType": {"text": "Aircraft"}}},
    ])
    def test_aircraft_from_normalized_and_ofac_source_types(self, record):
        assert detect_entity_type(record) == "Aircraft"

    def test_defaults_to_individual(self):
        assert detect_entity_type({}) == "Individual"


class TestMappingEngineEndToEnd:
    def test_constant_source_metadata_does_not_require_names(self):
        rules = [Rule("Individual", "Sources[].SourceURL", "string",
                      "sources", "constant", "https://example.test/list")]
        assert MappingEngine(rules).map_record({})["Sources"] == [
            {"SourceURL": "https://example.test/list"}
        ]

    def test_empty_constant_source_metadata_is_discarded(self):
        rules = [Rule("Individual", "Sources[].SourceURL", "string",
                      "sources", "constant", "")]
        assert not MappingEngine(rules).map_record({}).get("Sources")

    @pytest.mark.parametrize("value, expected", [("true", True), ("false", False)])
    def test_grouped_risk_model_setting_remains_a_boolean(self, value, expected):
        rules = [Rule("Individual", "RiskCategory.RiskModelEnabled", "boolean",
                      "risk", "constant", value)]
        assert MappingEngine(rules).map_record({})["RiskCategory"]["RiskModelEnabled"] is expected

    def test_constant_list_risk_label_is_not_discarded(self):
        rules = [
            Rule("Individual", "RiskCategory.Labels[].Type", "string", "risk", "constant", "List"),
            Rule("Individual", "RiskCategory.Labels[].Value", "string", "risk", "constant", "Regulatory"),
        ]
        assert MappingEngine(rules).map_record({})["RiskCategory"]["Labels"] == [
            {"Type": "List", "Value": "Regulatory"}
        ]

    def test_aircraft_uses_aircraft_rules_instead_of_individual_rules(self):
        rules = [
            Rule("Aircraft", "model", "string", None, "path", "model"),
            Rule("Individual", "individualName", "string", None, "path", "name"),
        ]
        engine = MappingEngine(rules)

        result = engine.map_record({
            "generalInfo": {"entityType": {"text": "Aircraft"}},
            "model": "IL-76TD",
            "name": "EP-GOL",
        })

        assert result == {"model": "IL-76TD"}

    def test_scalar_path_and_constant(self):
        rules = [
            Rule("Individual", "fullName", "string", None, "path", "name"),
            Rule("Individual", "source", "string", None, "constant", "OFAC"),
        ]
        engine = MappingEngine(rules)

        result = engine.map_record({"entity_type": "individual", "name": "Frank"})

        assert result == {"fullName": "Frank", "source": "OFAC"}

    def test_group_builds_one_object(self):
        rules = [
            Rule("Individual", "addresses[].city", "string", "addr", "path", "city"),
            Rule("Individual", "addresses[].country", "string", "addr", "constant", "US"),
        ]
        engine = MappingEngine(rules)

        result = engine.map_record({"entity_type": "individual", "city": "Baghdad"})

        assert result["addresses"] == [{"city": "Baghdad", "country": "US"}]

    def test_path_expand_produces_one_object_per_item(self):
        rules = [
            # the anchor rule (no leaf) marks which list to expand over
            Rule("Individual", "aliases[]", "string", "al", "path_expand", "akaList[]"),
            # each expanded item fills the leaf from its own "name"
            Rule("Individual", "aliases[].name", "string", "al", "path", "name"),
        ]
        engine = MappingEngine(rules)

        raw = {
            "entity_type": "individual",
            "akaList": [{"name": "Bob"}, {"name": "Bobby"}],
        }
        result = engine.map_record(raw)

        assert result["aliases"] == [{"name": "Bob"}, {"name": "Bobby"}]

    def test_rules_for_other_entity_types_are_ignored(self):
        rules = [
            Rule("Individual", "fullName", "string", None, "path", "name"),
            Rule("Vessel", "imo", "string", None, "path", "IMO number"),
        ]
        engine = MappingEngine(rules)

        # An individual record must not pick up the Vessel-only rule
        result = engine.map_record({"entity_type": "individual", "name": "Frank"})

        assert "imo" not in result
        assert result["fullName"] == "Frank"
