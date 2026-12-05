"""
Unit tests for transforms/preNormalization.py

Two layers are tested:

  1. The individual handlers (enum, before_parenthesis, remove_list_markers,
     date_format) -- pure string transforms.
  2. The PreNormalizationEngine end-to-end -- built from two small pandas
     DataFrames (standing in for the Excel rule sheets) so we can run a whole
     record through detect-entity-type + rule application without any file.
"""

import json

import pandas as pd
import pytest

from transforms.preNormalization import (
    BeforeParenthesisHandler,
    DateFormatHandler,
    EnumHandler,
    FlattenDictHandler,
    HtmlUnescapeHandler,
    HtmlToTextHandler,
    LanguageNameHandler,
    PreNormalizationEngine,
    RegexExtractAllHandler,
    RegexExtractHandler,
    RemoveListMarkersHandler,
    SplitPatternHandler,
    get_nested_values,
    parse_path,
    set_nested_value,
)

pytestmark = pytest.mark.unit


def test_html_to_text_converts_markup_and_preserves_paragraphs():
    handler = HtmlToTextHandler()
    assert handler.normalize("<p>First &amp; second</p><p>Another</p>", "").split() == ["First", "&", "second", "Another"]
    assert handler.normalize(None, "") is None
    with pytest.raises(TypeError):
        handler.normalize(["text"], "")


def test_html_unescape_decodes_one_layer_and_preserves_non_strings():
    handler = HtmlUnescapeHandler()
    assert handler.normalize("Fish &amp;amp; chips", "") == "Fish &amp; chips"
    assert handler.normalize(None, "") is None
    assert handler.normalize(["&amp;"], "") == ["&amp;"]


QUOTATION_OPTIONS = {
    "quotation_selectors": ["blockquote#class=twitter-tweet"],
    "attribution_pattern": r"(?m)^—\s+.+\(@[^)]+\)[^\n]+$",
}
QUOTATION_HTML = (
    '<blockquote class="twitter-tweet"><p>First &amp; second.</p>'
    '— Example Author (@example) April 19, 2018</blockquote>'
)


def test_html_to_text_preserves_multiple_quotation_and_author_boundaries():
    value = (
        "<p>Before.</p>" + QUOTATION_HTML + "<p>Between.</p>"
        + QUOTATION_HTML.replace("First &amp; second.", "Another statement.")
        + "<p>After.</p><blockquote>Ordinary quotation.</blockquote>"
    )

    result = HtmlToTextHandler().normalize(value, json.dumps(QUOTATION_OPTIONS))

    expected = (
        "Before. “First & second.” — Example Author (@example) April 19, 2018 "
        "Between. “Another statement.” — Example Author (@example) April 19, 2018 "
        "After. Ordinary quotation."
    )
    assert " ".join(result.split()) == expected
    assert "“First & second.”\n— Example Author" in result
    assert "“Another statement.”\n— Example Author" in result


@pytest.mark.parametrize("rule", ["", "{}", json.dumps(QUOTATION_OPTIONS)])
def test_html_to_text_keeps_ordinary_html_without_selected_quotations(rule):
    value = "<p>First &amp; second.</p><blockquote>Ordinary quotation.</blockquote>"
    handler = HtmlToTextHandler()
    assert handler.normalize(value, rule) == handler.normalize(value, "")


@pytest.mark.parametrize("rule, message", [
    ("not JSON", "must be blank or a JSON object"),
    ("[]", "must contain a JSON object"),
    ('{"unknown":true}', "Unknown html_to_text options"),
    ('{"quotation_selectors":"blockquote"}', "must be a list"),
    ('{"quotation_selectors":["blockquote"]}', "attribution_pattern is required"),
    (json.dumps({**QUOTATION_OPTIONS, "max_blocks": 0}), "positive integers"),
])
def test_html_to_text_rejects_invalid_options(rule, message):
    with pytest.raises(ValueError, match=message):
        HtmlToTextHandler().normalize(QUOTATION_HTML, rule)


def test_html_to_text_rejects_selected_quotation_without_recognized_author():
    with pytest.raises(ValueError, match="recognized attribution"):
        HtmlToTextHandler().normalize(
            '<blockquote class="twitter-tweet"><p>Statement without author.</p></blockquote>',
            json.dumps(QUOTATION_OPTIONS),
        )


@pytest.mark.parametrize("option, value, message", [
    ("max_html_chars", 10, "exceeds max_html_chars"),
    ("max_blocks", 1, "exceeds max_blocks"),
])
def test_html_to_text_enforces_configured_limits(option, value, message):
    with pytest.raises(ValueError, match=message):
        HtmlToTextHandler().normalize(
            QUOTATION_HTML * 2, json.dumps({**QUOTATION_OPTIONS, option: value})
        )


class TestFlattenDictHandler:
    OFFENSES = {"14": "Failure to comply", "16": "Unsatisfactory progress"}

    def test_default_joins_key_and_value_into_one_string(self):
        handler = FlattenDictHandler()
        assert handler.normalize(self.OFFENSES, "") == (
            "14: Failure to comply; 16: Unsatisfactory progress"
        )

    def test_list_mode_returns_one_string_per_entry(self):
        handler = FlattenDictHandler()
        assert handler.normalize(self.OFFENSES, "mode=list") == [
            "14: Failure to comply",
            "16: Unsatisfactory progress",
        ]

    def test_custom_format_and_newline_separator(self):
        handler = FlattenDictHandler()
        assert handler.normalize(self.OFFENSES, "format={value}|sep=\\n") == (
            "Failure to comply\nUnsatisfactory progress"
        )

    def test_non_dict_and_none_pass_through_unchanged(self):
        handler = FlattenDictHandler()
        assert handler.normalize("already a string", "") == "already a string"
        assert handler.normalize(None, "") is None
        assert handler.normalize({}, "") == ""


class TestSplitPatternHandler:
    """The handler splits a field into one object per named-group MATCH, using
    ``finditer`` so a single line that packs several values (e.g. a name with
    many ``a.k.a.`` aliases) yields several objects, not just the first."""

    RULE = r"a\.k\.a\.\s*(?P<alias>[^;)]+)"

    def test_one_line_with_many_matches_yields_one_object_each(self):
        handler = SplitPatternHandler()
        assert handler.normalize(
            "Afghan Support Committee (a.k.a. Ahya ul Turas; a.k.a. Jamiat Ayat)",
            self.RULE,
        ) == [{"alias": "Ahya ul Turas"}, {"alias": "Jamiat Ayat"}]

    def test_single_match_yields_single_object(self):
        handler = SplitPatternHandler()
        assert handler.normalize("Group (a.k.a. Solo)", self.RULE) == [
            {"alias": "Solo"}
        ]

    def test_unmatched_line_is_kept_whole_under_first_key(self):
        handler = SplitPatternHandler()
        assert handler.normalize("no markers here", self.RULE) == [
            {"alias": "no markers here"}
        ]

    def test_underscore_group_is_matched_but_discarded(self):
        handler = SplitPatternHandler()
        rule = r"(?P<name>.+?)\s*\((?P<_lang>[^()]+)\)\s*$"
        assert handler.normalize("Mohamed Ragab (Arabic)", rule) == [
            {"name": "Mohamed Ragab"}
        ]

    def test_non_string_passes_through_unchanged(self):
        handler = SplitPatternHandler()
        assert handler.normalize(None, self.RULE) is None
        assert handler.normalize(["already", "a", "list"], self.RULE) == [
            "already",
            "a",
            "list",
        ]


class TestLanguageNameHandler:
    """INTERPOL sends spoken languages as ISO 639-2/B codes; the handler
    resolves each to its English name via pycountry, leaving anything it
    cannot resolve (or a null) untouched so no value is ever dropped."""

    def test_maps_iso_639_2_codes_to_english_names(self):
        handler = LanguageNameHandler()
        assert handler.normalize("FRE", "") == "French"
        assert handler.normalize("GER", "") == "German"
        assert handler.normalize("CHI", "") == "Chinese"

    def test_tolerates_whitespace_and_case(self):
        handler = LanguageNameHandler()
        assert handler.normalize(" fre ", "") == "French"

    def test_unresolvable_collective_code_passes_through_unchanged(self):
        # ISO 639-2 collective codes (e.g. CAU Caucasian, DRA Dravidian) have
        # no single language name -> kept as-is rather than dropped.
        handler = LanguageNameHandler()
        assert handler.normalize("CAU", "") == "CAU"
        assert handler.normalize("DRA", "") == "DRA"

    def test_none_and_empty_pass_through_unchanged(self):
        handler = LanguageNameHandler()
        assert handler.normalize(None, "") is None
        assert handler.normalize("", "") == ""


class TestHandlers:
    def test_enum_maps_known_values_and_passes_through_unknown(self):
        handler = EnumHandler()
        rule = "Entity=Organization|Individual=Individual"

        assert handler.normalize("Entity", rule) == "Organization"
        assert handler.normalize("Individual", rule) == "Individual"
        assert handler.normalize("Other", rule) == "Other"  # unmapped -> unchanged
        assert handler.normalize(None, rule) is None

    def test_enum_lookup_returns_a_description_only_for_known_codes(self):
        handler = EnumHandler(mode="lookup")

        assert handler.normalize(" A ", "A=Apple") == "Apple"
        assert handler.normalize("B", "A=Apple") is None

    def test_enum_add_field_enriches_each_matching_item(self):
        handler = EnumHandler(mode="add_field")
        items = [{"code": "A"}, {"code": "B"}, {"code": "A", "name": "Existing"}]

        assert handler.normalize(items, "code -> name | A=Apple") == [
            {"code": "A", "name": "Apple"},
            {"code": "B"},
            {"code": "A", "name": "Existing"},
        ]
        assert items[0] == {"code": "A"}

    def test_remove_list_markers(self):
        handler = RemoveListMarkersHandler()
        assert handler.normalize("(a) Some Name", "") == "Some Name"

    def test_before_parenthesis(self):
        handler = BeforeParenthesisHandler()
        assert handler.normalize("Listing Date (EO 14024):", "") == "Listing Date"

    def test_date_format(self):
        handler = DateFormatHandler()
        assert handler.normalize("03/29/1965", "MM/DD/YYYY") == "1965-03-29"
        assert handler.normalize("29/03/1965", "DD/MM/YYYY") == "1965-03-29"
        # not a date -> returned unchanged
        assert handler.normalize("not a date", "MM/DD/YYYY") == "not a date"
        # unknown rule -> returned unchanged
        assert handler.normalize("03/29/1965", "WEIRD") == "03/29/1965"

    def test_regex_extract_strips_wrapping_quotes(self):
        # Reuse the existing regex_extract handler as a quote-stripper: capture
        # the inside with the quotes made OPTIONAL, so the pattern always
        # matches (a "between quotes" pattern would return "" for unquoted
        # aliases and wipe them).
        handler = RegexExtractHandler()
        rule = r'^"?(.*?)"?$'

        # FBI wraps nickname aliases in double quotes -> stripped
        assert handler.normalize('"La Firma"', rule) == "La Firma"
        # already-unquoted alias -> unchanged (not wiped to "")
        assert handler.normalize("Manuel Perez", rule) == "Manuel Perez"
        # a quote *inside* the name is preserved
        assert handler.normalize('Ali "Bob" Smith', rule) == 'Ali "Bob" Smith'


class TestRegexExtractAllHandler:
    """regex_extract_all keeps EVERY match (regex_extract keeps only the first),
    returning a list -- DTI-FTEB pulls all <img>/PDF URLs out of an HTML body."""

    def test_returns_every_capture_group_match(self):
        handler = RegexExtractAllHandler()
        html = '<p><img src="a.jpg"></p><p><img src="b.png"></p>'
        assert handler.normalize(html, r'<img[^>]+src="([^"]+)"') == ["a.jpg", "b.png"]

    def test_no_match_returns_empty_list(self):
        handler = RegexExtractAllHandler()
        assert handler.normalize("no images here", r'<img[^>]+src="([^"]+)"') == []

    def test_none_returns_empty_list(self):
        handler = RegexExtractAllHandler()
        assert handler.normalize(None, r'<img[^>]+src="([^"]+)"') == []


class TestTargetFieldRoutingEndToEnd:
    """target_field lands a rule's result on a NEW field instead of overwriting
    the field it read from -- so an HTML body reaches mapping intact while its
    extracted image URLs are collected onto ImageUrls (the DTI-FTEB setup)."""

    def _engine(self):
        source_config_df = pd.DataFrame(columns=["source", "entity_field"])
        prenorm_df = pd.DataFrame([{
            "source": "DTI", "field": "content.rendered", "entity_type": "*",
            "normalization_type": "regex_extract_all",
            "normalization_rule": r'<img[^>]+src="([^"]+)"',
            "target_field": "ImageUrls",
        }])
        return PreNormalizationEngine(prenorm_df, source_config_df)

    def test_extracts_to_new_field_without_touching_source(self):
        engine = self._engine()
        body = '<p><img src="x.jpg"></p><p><img src="y.png"></p>'
        result = engine.pre_normalize_record("DTI", {"content": {"rendered": body}})

        assert result["ImageUrls"] == ["x.jpg", "y.png"]
        # the HTML body is left untouched for the mapper
        assert result["content"]["rendered"] == body


class TestPathUtilities:
    def test_parse_path_marks_array_segments(self):
        assert parse_path("a.b[].c") == [("a", False), ("b", True), ("c", False)]

    def test_get_nested_values_scalar(self):
        data = {"a": {"b": "x"}}
        matches = get_nested_values(data, "a.b")

        assert len(matches) == 1
        assert matches[0][2] == "x"

    def test_get_nested_values_array(self):
        data = {"items": [{"v": 1}, {"v": 2}]}
        values = [m[2] for m in get_nested_values(data, "items[].v")]

        assert values == [1, 2]

    def test_set_nested_value_on_dict_and_list(self):
        d = {"k": "old"}
        set_nested_value(d, "k", "new")
        assert d["k"] == "new"

        lst = ["old"]
        set_nested_value(lst, 0, "new")
        assert lst[0] == "new"


class TestPreNormalizationEngineEndToEnd:
    def _engine(self):
        source_config_df = pd.DataFrame(
            [{"source": "OFAC", "entity_field": "type"}]
        )
        prenorm_df = pd.DataFrame([
            {"source": "OFAC", "field": "type", "entity_type": "*",
             "normalization_type": "enum", "normalization_rule": "person=Individual"},
            {"source": "OFAC", "field": "name", "entity_type": "*",
             "normalization_type": "before_parenthesis", "normalization_rule": ""},
        ])
        return PreNormalizationEngine(prenorm_df, source_config_df)

    def test_detect_entity_type_uses_enum_rule(self):
        engine = self._engine()
        assert engine.detect_entity_type("OFAC", {"type": "person"}) == "Individual"

    def test_pre_normalize_record_rewrites_entity_and_fields(self):
        engine = self._engine()

        result = engine.pre_normalize_record(
            "OFAC", {"type": "person", "name": "John (alias):"}
        )

        # entity field normalised from "person" -> "Individual"
        assert result["type"] == "Individual"
        # before_parenthesis applied to name
        assert result["name"] == "John"

    def test_original_record_is_not_mutated(self):
        engine = self._engine()
        raw = {"type": "person", "name": "John (alias):"}
        engine.pre_normalize_record("OFAC", raw)

        assert raw == {"type": "person", "name": "John (alias):"}  # deepcopied


class TestRuleSelectionAcrossRecords:
    """Rules grouped once per source still pick per-record by entity type."""

    def _engine(self):
        source_config_df = pd.DataFrame([{"source": "EU", "entity_field": "kind"}])
        prenorm_df = pd.DataFrame([
            {"source": "EU", "field": "kind", "entity_type": "*",
             "normalization_type": "enum", "normalization_rule": "P=Individual|E=Entity"},
            {"source": "EU", "field": "name", "entity_type": "Individual",
             "normalization_type": "before_parenthesis", "normalization_rule": ""},
            {"source": "OTHER", "field": "name", "entity_type": "*",
             "normalization_type": "before_parenthesis", "normalization_rule": ""},
        ])
        return PreNormalizationEngine(prenorm_df, source_config_df)

    def test_type_specific_rule_applies_only_to_its_type(self):
        engine = self._engine()

        person = engine.pre_normalize_record("EU", {"kind": "P", "name": "Ann (x)"})
        company = engine.pre_normalize_record("EU", {"kind": "E", "name": "Acme (y)"})
        person_again = engine.pre_normalize_record("EU", {"kind": "P", "name": "Bob (z)"})

        assert (person["entity_type"], person["name"]) == ("Individual", "Ann")
        assert (company["entity_type"], company["name"]) == ("Entity", "Acme (y)")
        assert person_again["name"] == "Bob"

    def test_unknown_source_gets_no_rules(self):
        engine = self._engine()

        assert engine.pre_normalize_record("NONE", {"name": "Ann (x)"}) == {"name": "Ann (x)"}


class TestAliasDequoteEndToEnd:
    """The FBI-WANTED alias-dequote setup, driven end-to-end via regex_extract.

    FBI has no sourceConfig row, so its entity_type stays None and the rule must
    carry entity_type "*" to apply. ``aliases`` is a list of bare strings, so
    the field path needs the ``[]`` to reach each element -- ``aliases`` (no
    brackets) would hand the whole list to the handler at once.
    """

    RULE = r'^"?(.*?)"?$'

    def _engine(self, field):
        # Empty source config -> no entity_field for FBI-WANTED (type stays None).
        source_config_df = pd.DataFrame(columns=["source", "entity_field"])
        prenorm_df = pd.DataFrame([{
            "source": "FBI-WANTED", "field": field, "entity_type": "*",
            "normalization_type": "regex_extract", "normalization_rule": self.RULE,
        }])
        return PreNormalizationEngine(prenorm_df, source_config_df)

    def test_strips_quotes_per_alias_element(self):
        engine = self._engine("aliases[]")

        result = engine.pre_normalize_record(
            "FBI-WANTED",
            {"aliases": ['"La Firma"', "Manuel Perez", '"El Chess"']},
        )

        # each element de-quoted independently; unquoted one left alone
        assert result["aliases"] == ["La Firma", "Manuel Perez", "El Chess"]

    def test_field_without_brackets_corrupts_the_list(self):
        # Guards the "needs aliases[]" reasoning. Pointed at the bare list path,
        # regex_extract receives the whole list and stringifies it (str(value)),
        # corrupting it into a string. That is exactly why the rule must use
        # aliases[] -- so each element is handled individually.
        engine = self._engine("aliases")

        result = engine.pre_normalize_record("FBI-WANTED", {"aliases": ['"La Firma"']})

        # no longer the original list -> proves the bracketless path is wrong
        assert result["aliases"] != ['"La Firma"']
        assert isinstance(result["aliases"], str)
