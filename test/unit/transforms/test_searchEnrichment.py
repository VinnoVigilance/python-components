"""
Unit tests for transforms/searchEnrichment.py

These functions precompute the "search-support" fields (a romanised name, a
token list, a phonetic key, a normalised id, an ISO2 country code) that
Elasticsearch would normally build. They are pure string transforms, so we can
pin their exact behaviour here.

country_to_iso2 accepts an explicit `valid_codes` set, so we test it without
needing the pickLists.xlsx file at all.
"""

import pytest

from transforms.searchEnrichment import (
    _pycountry_iso2,
    canonicalize_script,
    clean_person_name_for_search,
    country_to_iso2,
    country_code_to_name,
    detect_script,
    normalize_number,
    normalize_text,
    phonetic_key,
    to_english,
    tokenize,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("name,expected", [
    ("Atty. Garry V. De Guzman, CPA", "Garry V. De Guzman"),
    ("Dr. Prof. Maria Santos, Ph.D.", "Maria Santos"),
    ("Evelina G. Escudero PhD", "Evelina G. Escudero"),
    ("Cenon C. Audencial, Jr.", "Cenon C. Audencial, Jr."),
    ("John Smith III", "John Smith III"),
    ("John Dr. Smith", "John Dr. Smith"),
    ("Dr. No", "Dr. No"),
    ("Doctorow Smith", "Doctorow Smith"),
    ("Atty", "Atty"),
])
def test_clean_person_name_for_search(name, expected):
    assert clean_person_name_for_search(name) == expected


class TestCountryCodeToName:
    @pytest.mark.parametrize("code,name", [("SD", "Sudan"), (" na ", "Namibia")])
    def test_exact_allowed_code(self, code, name):
        assert country_code_to_name(code, {"SD", "NA"}) == name

    @pytest.mark.parametrize("code", [None, "", "Sudan", "SD,US", "ZZ", 123, []])
    def test_invalid_input_is_not_guessed(self, code):
        assert country_code_to_name(code, {"SD"}) == ""

    def test_known_code_must_be_allowed(self):
        assert country_code_to_name("SD", {"US"}) == ""

    def test_allowed_code_without_library_name_stays_empty(self):
        assert country_code_to_name("XK", {"XK"}) == ""


class TestToEnglish:
    def test_none_is_empty(self):
        assert to_english(None) == ""

    def test_latin_diacritics_are_folded(self):
        assert to_english("Müller") == "Muller"

    def test_non_latin_script_becomes_ascii(self):
        # Exact romanisation depends on anyascii, but it must be non-empty ASCII
        result = to_english("محمد")
        assert result != ""
        assert result.isascii()


class TestNormalizeText:
    def test_folds_lowercases_and_strips_punctuation(self):
        assert normalize_text("Frank Kakolele-Bwambale!") == "frank kakolele bwambale"

    def test_keeps_digits(self):
        assert normalize_text("Vessel 123") == "vessel 123"

    def test_none_is_empty(self):
        assert normalize_text(None) == ""


class TestTokenize:
    def test_splits_and_deduplicates_preserving_order(self):
        assert tokenize("Frank Kakolele Frank") == ["frank", "kakolele"]

    def test_empty_is_empty_list(self):
        assert tokenize("") == []


class TestPhoneticKey:
    def test_empty_is_empty(self):
        assert phonetic_key("") == []

    def test_is_deterministic(self):
        assert phonetic_key("Johnson") == phonetic_key("Johnson")

    def test_sounds_alike_spellings_collide(self):
        # The whole point: differently-spelled but same-sounding names match.
        assert phonetic_key("Smith") == phonetic_key("Smyth")

    def test_keeps_both_primary_and_secondary_renderings(self):
        # Smith has a real second pronunciation (SM0 / XMT), so both survive.
        assert phonetic_key("Smith") == ["SM0", "XMT"]

    def test_two_renderings_for_a_multi_word_name(self):
        # Whole-name primary rendering, then whole-name secondary rendering.
        assert phonetic_key("Johnson Smith") == ["JNSN SM0", "ANSN XMT"]

    def test_collapses_to_one_when_renderings_match(self):
        # No word here has a distinct secondary, so there is only one rendering.
        assert phonetic_key("Mohammed Ali") == ["MHMT AL"]


class TestNormalizeNumber:
    def test_strips_separators_and_uppercases(self):
        assert normalize_number("a-1234 / 56") == "A123456"

    def test_strips_quotes_and_dots(self):
        assert normalize_number('AB.12"34') == "AB1234"

    def test_none_is_empty(self):
        assert normalize_number(None) == ""


class TestDetectScript:
    def test_latin(self):
        assert detect_script("Frank") == "Latin"

    def test_arabic(self):
        assert detect_script("محمد") == "Arabic"

    def test_no_letters_is_empty(self):
        assert detect_script("123 !!") == ""


class TestCanonicalizeScript:
    def test_standard_label_is_kept(self):
        assert canonicalize_script("Latin") == "Latin"

    def test_standard_label_casing_is_fixed(self):
        assert canonicalize_script("latin") == "Latin"
        assert canonicalize_script("ARABIC") == "Arabic"

    def test_script_suffix_is_ignored(self):
        assert canonicalize_script("Latin script") == "Latin"

    def test_known_variant_is_mapped(self):
        # ISO 15924 codes / alternate names for the same script.
        assert canonicalize_script("Han") == "Chinese"
        assert canonicalize_script("Cyrl") == "Cyrillic"

    def test_non_latin_text_falls_back_to_detection(self):
        # An original-script name landed in the field, not a label.
        assert canonicalize_script("محمد") == "Arabic"

    def test_unknown_latin_label_is_not_guessed(self):
        # "Farsi" is a language written in Latin letters; must not become Latin.
        assert canonicalize_script("Farsi") == ""

    def test_empty_and_none(self):
        assert canonicalize_script("") == ""
        assert canonicalize_script(None) == ""


class TestCountryToIso2:
    # A small explicit allow-list stands in for the picklist.
    VALID = {"IR", "US", "CD", "KP", "CN", "LC"}

    def test_alias_table_resolves_qualified_name(self):
        assert country_to_iso2("Iran (Islamic Republic of)", self.VALID) == "IR"

    def test_alias_table_resolves_historical_name(self):
        assert country_to_iso2("Zaire", self.VALID) == "CD"

    def test_curly_apostrophe_resolves(self):
        assert country_to_iso2("People’s Republic of China", self.VALID) == "CN"

    def test_alias_table_resolves_abbreviated_name(self):
        assert country_to_iso2("St. Lucia", self.VALID) == "LC"

    @pytest.mark.parametrize(
        "name, code",
        [
            ("Hong Kong SAR, China", "HK"),
            ("Democratic Republic of Congo", "CD"),
            ("Turkey", "TR"),
            ("Taipei China", "TW"),
            ("Republic of Kosovo", "XK"),
        ],
    )
    def test_alias_table_resolves_ebrd_spellings(self, name, code):
        assert country_to_iso2(name, {"HK", "CD", "TR", "TW", "XK"}) == code

    def test_comma_separated_countries_return_empty(self):
        assert country_to_iso2("Lebanon, Jordan", {"LB", "JO"}) == ""

    def test_meti_lebanon_name_resolves_only_when_allowed(self):
        assert country_to_iso2("Republic of Lebanon", {"LB"}) == "LB"
        assert country_to_iso2("Republic of Lebanon", {"IR"}) == ""

    def test_pycountry_resolves_plain_name(self):
        assert country_to_iso2("United States", self.VALID) == "US"

    def test_resolved_but_not_allowed_returns_empty(self):
        # 'United States' resolves to US, but US is not in this allow-list
        assert country_to_iso2("United States", {"IR"}) == ""

    def test_collapsed_multi_country_string_returns_empty(self):
        assert country_to_iso2("['Chad', 'Sudan']", self.VALID) == ""

    def test_unresolvable_returns_empty(self):
        assert country_to_iso2("Atlantis", self.VALID) == ""

    def test_none_and_blank_return_empty(self):
        assert country_to_iso2(None, self.VALID) == ""
        assert country_to_iso2("   ", self.VALID) == ""

    def test_repeated_name_is_looked_up_once(self):
        _pycountry_iso2.cache_clear()

        first = country_to_iso2("Islamic Republic of Iran", self.VALID)
        misses = _pycountry_iso2.cache_info().misses
        assert misses > 0
        second = country_to_iso2("Islamic Republic of Iran", self.VALID)

        assert first == second == "IR"
        assert _pycountry_iso2.cache_info().misses == misses
