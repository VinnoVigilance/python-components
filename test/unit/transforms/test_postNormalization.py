"""
Unit tests for transforms/postNormalization.py

Post-normalization runs a set of rule-driven handlers over each canonical
record: filling dependent fields, normalising dates, deduplicating arrays, and
computing the search-support fields. Each handler is a pure transform on an
entity dict, so we test them directly, plus the engine end-to-end from a small
rules DataFrame.
"""

from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

from transforms.postNormalization import (
    PostNormalizationEngine,
    _split_array_path,
    _strip_html,
    date_component_handler,
    date_assumption_to_occupation_handler,
    date_normalization_handler,
    date_window_status_handler,
    deduplicate_all_arrays_handler,
    empty_dependency_handler,
    enum_normalize_handler,
    normalize_body_text_handler,
    sanitize_html_handler,
    search_enrich_handler,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("field", ["Attachments", "URLs"])
def test_url_cleanup_preserves_internal_whitespace_only_when_enabled(field):
    original = "  https://example.test/a  b?x=1&amp;y=2\u200b  "
    enabled = {field: [{"URL": original}]}
    default = {field: [{"URL": original}]}
    rule = {"condition_path": f"{field}[].URL"}

    sanitize_html_handler(enabled, rule, {"preserve_url_whitespace": True})
    sanitize_html_handler(default, rule, {})

    assert enabled[field][0]["URL"] == "https://example.test/a  b?x=1&y=2"
    assert default[field][0]["URL"] == "https://example.test/a b?x=1&y=2"


def test_url_setting_does_not_change_text_cleanup():
    entity = {"Content": {"Title": "<b>One  Two</b>"}}
    sanitize_html_handler(entity, {"condition_path": "Content.Title"},
                          {"preserve_url_whitespace": True})
    assert entity["Content"]["Title"] == "One Two"


class TestDateWindowStatusHandler:
    RULE = {
        "condition_path": "Measures[].EffectiveDate",
        "target_path": "Measures[].Status",
        "value": "end=EndDate|open=PERMANENT",
    }
    CONFIG = {"date_order": "YMD"}
    # Anchor dates on the current year so the test never goes stale, and stay
    # inside the resolver's believable range (MIN 1850 .. MAX 2200).
    YEAR = datetime.now().year
    PAST = f"{YEAR - 5}-01-01"
    FUTURE = f"{YEAR + 5}-01-01"

    def _status(self, start, end, duration=None):
        measure = {"EffectiveDate": start, "EndDate": end}
        if duration is not None:
            measure["Duration"] = duration
        entity = {"Measures": [measure]}
        date_window_status_handler(entity, self.RULE, self.CONFIG)
        return entity["Measures"][0]["Status"]

    def test_today_inside_window_is_active(self):
        assert self._status(self.PAST, self.FUTURE) == "Active"

    def test_past_end_is_unknown(self):
        # A lapsed end does not prove the measure ended -> Unknown, never Inactive.
        assert self._status(self.PAST, f"{self.YEAR - 1}-12-31") == "Unknown"

    def test_before_start_is_unknown(self):
        # A measure whose start is in the future has not begun -> Unknown.
        assert self._status(f"{self.YEAR + 1}-01-01", self.FUTURE) == "Unknown"

    def test_start_with_no_end_and_no_marker_is_unknown(self):
        # A missing end without an open-ended marker is not provably active.
        assert self._status(self.PAST, "") == "Unknown"

    def test_open_ended_marker_is_active_without_dates(self):
        # An open-ended Duration marker means in force, no dates needed.
        assert self._status("", "", duration="Ongoing") == "Active"

    def test_marker_overrides_date_window(self):
        # The marker wins even when the dates alone would not read active.
        assert self._status(f"{self.YEAR + 1}-01-01", "", duration="Permanent") == "Active"

    def test_leaves_non_list_measures_untouched(self):
        entity = {"Measures": None}
        date_window_status_handler(entity, self.RULE, self.CONFIG)
        assert entity == {"Measures": None}

    def test_global_rule_preserves_existing_status(self):
        entity = {"Measures": [{"EffectiveDate": self.PAST, "EndDate": self.PAST,
                                "Status": "PreSet"}]}
        date_window_status_handler(entity, self.RULE, {"date_order": "YMD"})
        assert entity["Measures"][0]["Status"] == "PreSet"

    def test_global_rule_applies_to_active_window(self):
        entity = {"Measures": [{"EffectiveDate": self.PAST, "EndDate": self.FUTURE}]}
        date_window_status_handler(entity, self.RULE, {"date_order": "YMD"})
        assert entity["Measures"][0]["Status"] == "Active"
    def test_category_hold_forces_status_over_date_window(self):
        # A temporarily-removed record is inside its window (would be Active) but
        # the category hold forces Inactive.
        rule = {
            **self.RULE,
            "value": (
                "end=EndDate|hold_type=Category"
                "|hold_values=TEMPORARY_REMOVED_BLACKLISTED_ENTITIES"
                "|hold_status=Inactive"
            ),
        }
        entity = {
            "Measures": [{"EffectiveDate": self.PAST, "EndDate": self.FUTURE}],
            "additionalInfo": [
                {"Type": "Category", "Value": "TEMPORARY_REMOVED_BLACKLISTED_ENTITIES"},
            ],
        }
        date_window_status_handler(entity, rule, self.CONFIG)
        assert entity["Measures"][0]["Status"] == "Inactive"

    def test_category_hold_ignored_for_other_categories(self):
        rule = {
            **self.RULE,
            "value": (
                "end=EndDate|hold_type=Category"
                "|hold_values=TEMPORARY_REMOVED_BLACKLISTED_ENTITIES"
                "|hold_status=Inactive"
            ),
        }
        entity = {
            "Measures": [{"EffectiveDate": self.PAST, "EndDate": self.FUTURE}],
            "additionalInfo": [
                {"Type": "Category", "Value": "BLACKLISTED_ENTITIES"},
            ],
        }
        date_window_status_handler(entity, rule, self.CONFIG)
        assert entity["Measures"][0]["Status"] == "Active"


def test_split_array_path():
    assert _split_array_path("Names[].Name") == ("Names", "Name")


class TestSearchEnrichHandler:
    def test_country_name_enrichment_preserves_existing_names(self, monkeypatch):
        monkeypatch.setattr("transforms.searchEnrichment._load_valid_iso2",
                            lambda: {"SD", "NA"})
        entity = {"Countries": [
            {"CountryCode": "SD", "CountryName": ""},
            {"CountryCode": "NA"},
            {"CountryCode": "SD", "CountryName": "Source-provided name"},
            {"CountryCode": "ZZ", "CountryName": ""},
        ]}
        search_enrich_handler(entity, {
            "condition_path": "Countries[].CountryCode",
            "condition": "IF_EMPTY",
            "target_path": "Countries[].CountryName",
            "action": "COUNTRY_NAME",
        })
        assert [c["CountryName"] for c in entity["Countries"]] == [
            "Sudan", "Namibia", "Source-provided name", "",
        ]

    def test_normalize_writes_computed_field(self):
        entity = {"Names": [{"Name": "Frank Müller"}]}
        rule = {
            "condition_path": "Names[].Name",
            "target_path": "Names[].Normalized_Name",
            "action": "NORMALIZE",
        }
        search_enrich_handler(entity, rule)

        assert entity["Names"][0]["Normalized_Name"] == "frank muller"

    @pytest.mark.parametrize("entity_type,expected", [
        ("Individual", "garry v de guzman"),
        ("Entity", "atty garry v de guzman cpa"),
        ("Vessel", "atty garry v de guzman cpa"),
        (None, "atty garry v de guzman cpa"),
    ])
    def test_person_title_cleanup_only_for_individual_search_fields(self, entity_type, expected):
        name = "Atty. Garry V. De Guzman, CPA"
        entity = {"EntityType": entity_type, "Names": [{"Name": name}], "Aliases": [{"Alias": name}]}
        for array, source, normalized in (("Names", "Name", "Normalized_Name"),
                                           ("Aliases", "Alias", "Normalized_Alias")):
            for action, target in (("NORMALIZE", normalized), ("TOKENIZE", "Search_Tokens"),
                                   ("PHONETIC", "Phonetic_Key")):
                search_enrich_handler(entity, {
                    "condition_path": f"{array}[].{source}",
                    "target_path": f"{array}[].{target}", "action": action,
                })
            assert entity[array][0][source] == name
            assert entity[array][0][normalized] == expected
            assert entity[array][0]["Search_Tokens"] == expected.split()
        assert entity["Names"][0]["Phonetic_Key"] == entity["Aliases"][0]["Phonetic_Key"]

    def test_script_is_derived_from_name_when_empty(self):
        entity = {"Names": [{"Name": "محمد"}]}
        rule = {
            "condition_path": "Names[].Name",
            "target_path": "Names[].Script",
            "action": "SCRIPT",
            "condition": "IF_EMPTY",
        }
        search_enrich_handler(entity, rule)

        # No source script -> derived from the name's characters
        assert entity["Names"][0]["Script"] == "Arabic"

    def test_if_empty_leaves_existing_script_untouched(self):
        entity = {"Names": [{"Name": "محمد", "Script": "Latin"}]}
        rule = {
            "condition_path": "Names[].Name",
            "target_path": "Names[].Script",
            "action": "SCRIPT",
            "condition": "IF_EMPTY",
        }
        search_enrich_handler(entity, rule)

        # Script already present -> the derive step does not override it
        assert entity["Names"][0]["Script"] == "Latin"

    def test_canonical_script_normalizes_source_value(self):
        entity = {"Names": [{"Name": "Frank", "Script": "Han"}]}
        rule = {
            "condition_path": "Names[].Script",
            "target_path": "Names[].Script",
            "action": "CANONICAL_SCRIPT",
        }
        search_enrich_handler(entity, rule)

        # A non-standard source label is mapped to the canonical one
        assert entity["Names"][0]["Script"] == "Chinese"


class TestDateNormalizationHandler:
    def test_resolves_date_rows(self):
        entity = {"Dates": [{"Year": "1980", "Month": "01", "Day": "15"}]}
        date_normalization_handler(entity, {"condition_path": "Dates"}, {"date_order": "DMY"})

        assert entity["Dates"][0]["FullDate"] == "1980-01-15"

    def test_missing_date_order_raises(self):
        entity = {"Dates": [{"Year": "1980"}]}
        with pytest.raises(ValueError, match="date_order"):
            date_normalization_handler(entity, {"condition_path": "Dates"}, {})


class TestDateComponentHandler:
    RULE = {
        "condition_path": "Occupations[]",
        "value": "day=SinceDay,ToDay|month=SinceMonth,ToMonth|year=SinceYear,ToYear",
    }

    def test_normalizes_month_day_year_forms(self):
        entity = {"Occupations": [{
            "SinceMonth": "February", "ToMonth": "2",
            "SinceDay": "5", "SinceYear": "2025", "ToYear": "2028",
        }]}
        date_component_handler(entity, self.RULE)

        occ = entity["Occupations"][0]
        assert occ["SinceMonth"] == "02"
        assert occ["ToMonth"] == "02"
        assert occ["SinceDay"] == "05"
        assert occ["SinceYear"] == "2025"
        assert occ["ToYear"] == "2028"

    def test_invalid_components_are_blanked(self):
        entity = {"Occupations": [{
            "SinceMonth": "13", "SinceDay": "garbage", "SinceYear": "99",
        }]}
        date_component_handler(entity, self.RULE)

        occ = entity["Occupations"][0]
        assert occ["SinceMonth"] == ""
        assert occ["SinceDay"] == ""
        assert occ["SinceYear"] == ""

    def test_only_a_single_mode_is_applied(self):
        rule = {"condition_path": "VesselDetails[]", "value": "year=YearBuilt"}
        entity = {"VesselDetails": [{"YearBuilt": "1999"}, {"YearBuilt": "N/A"}]}
        date_component_handler(entity, rule)

        assert entity["VesselDetails"][0]["YearBuilt"] == "1999"
        assert entity["VesselDetails"][1]["YearBuilt"] == ""

    def test_missing_array_and_absent_leaf_are_no_ops(self):
        entity = {"Names": [{"Name": "x"}], "Occupations": [{"OccupationTitle": "Mayor"}]}
        date_component_handler(entity, self.RULE)

        assert entity == {
            "Names": [{"Name": "x"}],
            "Occupations": [{"OccupationTitle": "Mayor"}],
        }


def test_date_assumption_is_copied_to_occupation_start_without_losing_comment():
    entity = {
        "Comments": [{
            "Type": "Biography",
            "Text": "Date of Assumption to Office: Appointment Date: June 8, 2026",
        }],
        "Occupations": [{
            "OccupationTitle": "Chairperson",
            "SinceDay": "",
            "SinceMonth": "",
            "SinceYear": "",
        }],
    }
    date_assumption_to_occupation_handler(
        entity,
        {
            "condition_path": "Comments[].Text",
            "target_path": "Occupations[]",
            "value": (
                r"Date of Assumption to Office:\s*(?:Appointment Date:\s*)?"
                r"(\d{1,2}\s+[A-Za-z]+\s+\d{4}|"
                r"[A-Za-z]+\s+\d{1,2},\s*\d{4})"
            ),
        },
        {"date_order": "MDY"},
    )
    assert entity["Occupations"][0]["SinceDay"] == "08"
    assert entity["Occupations"][0]["SinceMonth"] == "06"
    assert entity["Occupations"][0]["SinceYear"] == "2026"
    assert "June 8, 2026" in entity["Comments"][0]["Text"]


def test_date_assumption_supports_day_first_dates():
    entity = {
        "Comments": [{"Text": "Date of Assumption to Office: 2 May 2025"}],
        "Occupations": [{}],
    }
    date_assumption_to_occupation_handler(entity, {"value": ""}, {"date_order": "MDY"})
    assert entity["Occupations"][0] == {
        "SinceDay": "02", "SinceMonth": "05", "SinceYear": "2025",
    }


class TestEnumNormalizeHandler:
    # The rule that turns each source's raw approximate word into "true"/"false".
    RULE = {
        "condition_path": "Dates[].IsApproximate",
        "target_path": "Dates[].IsApproximate",
        "value": "true=true|approximately=true|circa=true|exact=false|false=false",
    }

    def test_maps_word_to_settled_value(self):
        entity = {"Dates": [{"IsApproximate": "APPROXIMATELY"}]}
        enum_normalize_handler(entity, self.RULE)

        # UN's "APPROXIMATELY" -> canonical "true" (case-insensitive)
        assert entity["Dates"][0]["IsApproximate"] == "true"

    def test_exact_becomes_false(self):
        entity = {"Dates": [{"IsApproximate": "EXACT"}]}
        enum_normalize_handler(entity, self.RULE)

        assert entity["Dates"][0]["IsApproximate"] == "false"

    def test_unlisted_word_is_left_unchanged(self):
        entity = {"Dates": [{"IsApproximate": "maybe"}]}
        enum_normalize_handler(entity, self.RULE)

        assert entity["Dates"][0]["IsApproximate"] == "maybe"


class TestDeduplicateAllArraysHandler:
    def test_removes_duplicate_array_items(self):
        entity = {"Names": [{"Name": "A"}, {"Name": "A"}, {"Name": "B"}]}
        deduplicate_all_arrays_handler(entity, {})

        assert entity["Names"] == [{"Name": "A"}, {"Name": "B"}]


class TestEmptyDependencyHandler:
    def test_fills_target_only_where_source_is_empty(self):
        entity = {"Names": [{"Name": ""}, {"Name": "Bob"}]}
        rule = {
            "condition_path": "Names[].Name",
            "target_path": "Names[].Type",
            "value": "primary",
        }
        empty_dependency_handler(entity, rule)

        assert entity["Names"][0]["Type"] == "primary"
        assert "Type" not in entity["Names"][1]


class TestSanitizeHtmlHandler:
    @pytest.mark.parametrize(
        "text",
        ["<p>Central\u200b Bank\ufeff</p>", "<p>Central&#8203; Bank&#65279;</p>"],
    )
    def test_removes_literal_and_entity_encoded_invisible_artifacts(self, text):
        assert _strip_html(text) == "Central Bank"

    def test_preserves_language_significant_joiners(self):
        text = "می\u200cرود ا\u200dب"
        assert _strip_html(f"<p>{text}</p>") == text

    def test_removes_tags_and_unescapes_entities(self):
        assert (
            _strip_html("<p>Wanted for <b>fraud</b> &amp; theft.</p>")
            == "Wanted for fraud & theft."
        )

    def test_block_tags_become_space_not_glue(self):
        # </p><p> between sentences must not weld the words together
        assert _strip_html("the FBI</p><p>Reward up to") == "the FBI Reward up to"

    def test_double_encoded_tag_is_removed(self):
        # A literal &lt;p&gt; sitting inside real tags: unescape-first turns it
        # back into a <p> so the strip catches it too (the bug this guards).
        assert _strip_html("<p>&lt;p&gt;To provide info</p>") == "To provide info"

    def test_non_string_passes_through(self):
        assert _strip_html(None) is None

    def test_handler_cleans_every_element(self):
        entity = {
            "Comments": [
                {"Type": "Summary", "Text": "<p>armed &amp; dangerous</p>"},
                {"Type": "Remarks", "Text": "no markup here"},
            ]
        }
        sanitize_html_handler(entity, {"condition_path": "Comments[].Text"})

        assert entity["Comments"][0]["Text"] == "armed & dangerous"
        assert entity["Comments"][1]["Text"] == "no markup here"

    def test_missing_array_is_a_no_op(self):
        entity = {"Names": [{"Name": "x"}]}
        sanitize_html_handler(entity, {"condition_path": "Comments[].text"})

        assert entity == {"Names": [{"Name": "x"}]}

    def test_non_string_leaf_is_left_untouched(self):
        # the isinstance(str) guard keeps structured values safe
        entity = {"additionalInfo": [{"Value": 5000}]}
        sanitize_html_handler(entity, {"condition_path": "additionalInfo[].Value"})

        assert entity["additionalInfo"][0]["Value"] == 5000

    def test_handler_cleans_a_nested_scalar_field(self):
        entity = {"Content": {"Title": "National gov&#8217;t to continue monitoring"}}
        sanitize_html_handler(entity, {"condition_path": "Content.Title"})

        assert entity["Content"]["Title"] == "National gov’t to continue monitoring"

    def test_handler_decodes_ampersands_in_urls(self):
        entity = {"Attachments": [{"Type": "Image", "URL": "https://x.org/a.png?ixlib=rb&amp;q=45"}]}
        sanitize_html_handler(entity, {"condition_path": "Attachments[].URL"})

        assert entity["Attachments"][0]["URL"] == "https://x.org/a.png?ixlib=rb&q=45"

    def test_missing_scalar_parent_is_a_no_op(self):
        entity = {"Names": []}
        sanitize_html_handler(entity, {"condition_path": "Content.Title"})

        assert entity == {"Names": []}


class TestNormalizeBodyTextHandler:
    def test_plain_text_cleanup_preserves_original_and_literal_content(self):
        original = "  Cafe\u0301  <CASE_ID> &amp;\r\n\r\n\r\nNext\u200b  "
        entity = {"Content": {"BodyOriginalValue": original, "BodyText": original}}
        normalize_body_text_handler(entity, {})
        assert entity["Content"]["BodyText"] == "Café <CASE_ID> &amp;\n\nNext"
        assert entity["Content"]["BodyOriginalValue"] == original

    def test_missing_and_null_body_are_preserved(self):
        entity = {"Content": {"BodyOriginalValue": "original"}}
        normalize_body_text_handler(entity, {})
        assert "BodyText" not in entity["Content"]
        entity["Content"]["BodyText"] = None
        normalize_body_text_handler(entity, {})
        assert entity["Content"]["BodyText"] is None

    def test_invalid_body_type_is_rejected(self):
        with pytest.raises(TypeError, match="BodyText"):
            normalize_body_text_handler({"Content": {"BodyText": ["body"]}}, {})


class TestEngineEndToEnd:
    def test_body_cleanup_does_not_mutate_input(self):
        rules = pd.DataFrame([{"rule_type": "NORMALIZE_BODY_TEXT"}])
        engine = PostNormalizationEngine(rules, config={})
        record = {"Content": {"BodyOriginalValue": "  raw  ", "BodyText": "  Case <CASE_ID> &amp;  "}}
        result = engine.post_normalize_record(record)
        assert result["Content"]["BodyText"] == "Case <CASE_ID> &amp;"
        assert record["Content"]["BodyText"] == "  Case <CASE_ID> &amp;  "

    def test_workbook_comment_rules_use_canonical_field_names(self):
        rules_path = Path(__file__).resolve().parents[3] / "data" / "rules" / "postNormalization.xlsx"
        rules = pd.read_excel(rules_path)
        comment_rules = rules[
            rules["condition_path"].fillna("").str.startswith("Comments[].")
        ]
        engine = PostNormalizationEngine(comment_rules, config={})
        record = {"Comments": [
            {"Type": "Remarks", "Text": "<p>armed &amp; dangerous</p>"},
            {"Type": "Remarks", "Text": ""},
        ]}

        comments = engine.post_normalize_record(record)["Comments"]

        assert comments[0] == {"Type": "Remarks", "Text": "armed & dangerous"}
        # The empty-dependency rule must operate on Type, not add a lowercase key.
        assert comments[1]["Type"] != "Remarks"
        assert "type" not in comments[1]

    def test_runs_rules_and_does_not_mutate_input(self):
        rules_df = pd.DataFrame([{
            "rule_type": "SEARCH_ENRICH",
            "condition_path": "Names[].Name",
            "target_path": "Names[].Normalized_Name",
            "action": "NORMALIZE",
            "condition": "",
        }])
        engine = PostNormalizationEngine(rules_df, config={})

        record = {"Names": [{"Name": "Frank Müller"}]}
        result = engine.post_normalize_record(record)

        assert result["Names"][0]["Normalized_Name"] == "frank muller"
        # original untouched (engine deepcopies)
        assert "Normalized_Name" not in record["Names"][0]
