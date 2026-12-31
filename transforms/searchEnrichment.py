"""Precompute the search-support fields Elasticsearch would normally build at
index time.

Elasticsearch is deferred, so instead of relying on an analyzer chain at query
time we materialise the same artefacts into each canonical record: a
transliterated + folded name, a token list, and a phonetic key. Every function
here is a pure ``str -> str`` (or ``str -> list``) transform with no I/O, so the
post-normalization handlers can call them per Name/Alias and the whole thing
stays unit-testable in isolation.

The design choice that makes this tractable across scripts is *transliterate
first*: ``anyascii`` romanises any script (Arabic, Cyrillic, CJK, Greek...) to
ASCII, and every downstream step (fold, tokenize, phonetic) then runs on that
single romanised form. One code path covers every language, and the phonetic
key works for non-Latin names too.

Known limitation: transliteration is lossy. Unvocalised Arabic ("محمد" ->
"mhmd") drops the short vowels the Latin spelling ("Muhammad") keeps, so their
phonetic keys will not always collide. That is inherent to romanising an
abjad, not a defect here.
"""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import pandas as pd
import pycountry
from anyascii import anyascii
from doublemetaphone import doublemetaphone


# Unicode-name prefix -> a coarse script/language label. Detection is by the
# dominant script of the *original* (pre-transliteration) text, because once a
# name is romanised every script looks Latin. These are scripts, not languages:
# a script maps to a language only where it is effectively 1:1 for the names we
# see (Arabic, Han, Hangul...); Latin and Cyrillic are left as the script name
# since one script covers many languages.
_SCRIPT_LABELS = {
    "LATIN": "Latin",
    "ARABIC": "Arabic",
    "CYRILLIC": "Cyrillic",
    "GREEK": "Greek",
    "HEBREW": "Hebrew",
    "CJK": "Chinese",
    "HANGUL": "Korean",
    "HIRAGANA": "Japanese",
    "KATAKANA": "Japanese",
    "DEVANAGARI": "Devanagari",
    "THAI": "Thai",
}

# The canonical labels above, keyed by their lowercased form, so a source value
# that is *already* a standard label (any casing) is recognised and kept. This
# is the first thing canonicalize_script checks.
_CANONICAL_SCRIPTS = {label.lower(): label for label in _SCRIPT_LABELS.values()}

# Only remove recognized titles at the beginning and credentials at the end.
# Suffixes such as Jr. and III remain part of the name used for matching.
_PERSON_TITLE = re.compile(r"^(?:atty|dr|prof|mr|mrs|ms|hon)\.?\s+", re.IGNORECASE)
_PERSON_CREDENTIAL = re.compile(
    r"(?:,\s*(?:ph\.?\s*d\.?|m\.?d\.?|c\.?p\.?a\.?|m\.?b\.?a\.?|j\.?d\.?)"
    r"|\s+ph\.?\s*d\.?)\s*$", re.IGNORECASE,
)


def clean_person_name_for_search(text):
    """Remove common titles and credentials from a person's search copy only.

    Keep the published name intact. Require at least two remaining name tokens
    and only remove recognized boundary tokens, so ambiguous cases stay as-is.
    """
    if not isinstance(text, str):
        return text

    cleaned = text.strip()
    while True:
        updated = _PERSON_TITLE.sub("", cleaned, count=1)
        updated = _PERSON_CREDENTIAL.sub("", updated, count=1).strip()
        if updated == cleaned:
            break
        cleaned = updated

    if len(re.findall(r"[^\W\d_]+", cleaned, re.UNICODE)) < 2:
        return text
    return cleaned

# The non-standard spellings and ISO 15924 codes sources publish for the same
# script. Only variants live here — the standard labels themselves are matched
# via _CANONICAL_SCRIPTS above, so they are not repeated.
_SCRIPT_ALIASES = {
    "latn": "Latin", "roman": "Latin",
    "cyrl": "Cyrillic", "cyr": "Cyrillic",
    "arab": "Arabic", "aran": "Arabic", "perso-arabic": "Arabic",
    "grek": "Greek",
    "hebr": "Hebrew",
    "han": "Chinese", "hani": "Chinese", "hans": "Chinese", "hant": "Chinese",
    "hanzi": "Chinese", "cjk": "Chinese", "kanji": "Chinese",
    "hang": "Korean", "hangul": "Korean", "kore": "Korean",
    "kana": "Japanese", "hira": "Japanese", "hiragana": "Japanese",
    "katakana": "Japanese", "jpan": "Japanese",
    "deva": "Devanagari",
}


def to_english(text) -> str:
    """Romanise any script to ASCII. The single entry point every other
    transform builds on."""
    if text is None:
        return ""

    return anyascii(str(text)).strip()


def normalize_text(text) -> str:
    """Fold a name to a canonical comparison form: romanise, strip diacritics,
    lowercase, drop punctuation, collapse whitespace.

    Mirrors an Elasticsearch ``lowercase`` + ``asciifolding`` + ``trim``
    normalizer. Digits are kept (vessel names, ordinals); everything else that
    is not ``a-z0-9`` becomes a separator.
    """
    english = to_english(text)

    if not english:
        return ""

    # anyascii already returns ASCII, but a defensive NFKD + combining-mark
    # strip costs nothing and guards against any stray composed character.
    english = unicodedata.normalize("NFKD", english)
    english = "".join(c for c in english if not unicodedata.combining(c))

    english = english.lower()
    english = re.sub(r"[^a-z0-9]+", " ", english)

    return english.strip()


def tokenize(text) -> list:
    """Split the folded form into de-duplicated tokens, order preserved.

    Mirrors an Elasticsearch ``standard`` tokenizer feeding a ``unique`` filter,
    so partial-name search ("kakolele") can hit a full name ("Frank Kakolele
    Bwambale").
    """
    normalized = normalize_text(text)

    if not normalized:
        return []

    seen = set()
    tokens = []

    for token in normalized.split(" "):
        if token and token not in seen:
            seen.add(token)
            tokens.append(token)

    return tokens


def phonetic_key(text) -> list:
    """Build Double Metaphone keys so "sounds-like" spellings collide
    (Mohammed / Muhammad / Mohamad).

    Returns up to two whole-name renderings: the name spelled out in each
    word's *primary* code, and the name spelled out in each word's *secondary*
    code. Double Metaphone emits two codes per word for names with a second
    plausible pronunciation (Smith -> SM0 / XMT), so keeping both catches those
    variants. Each rendering is still computed per word and space-joined, so
    multi-word names stay aligned token-for-token. When a word has no distinct
    secondary the primary stands in, and when the two renderings come out
    identical the result collapses to a single entry.
    """
    primary_parts = []
    secondary_parts = []

    for token in tokenize(text):
        primary, secondary = doublemetaphone(token)
        primary_parts.append(primary or secondary)
        secondary_parts.append(secondary or primary)

    primary_key = " ".join(part for part in primary_parts if part)
    secondary_key = " ".join(part for part in secondary_parts if part)

    if not primary_key:
        return []

    keys = [primary_key]

    if secondary_key and secondary_key != primary_key:
        keys.append(secondary_key)

    return keys


def detect_script(text) -> str:
    """Return a coarse script label (Latin/Arabic/Cyrillic/...) for the dominant
    script of the *original* text, or "" if it has no letters.

    This is script detection, not language detection: from characters alone you
    can tell Arabic from Cyrillic but not English from French. Callers use it to
    *derive* a name's script from its characters when the source gives none.
    """
    if text is None:
        return ""

    counts = {}

    for ch in str(text):
        if not ch.isalpha():
            continue

        try:
            name = unicodedata.name(ch)
        except ValueError:
            continue

        prefix = name.split(" ")[0]
        label = _SCRIPT_LABELS.get(prefix)

        if label:
            counts[label] = counts.get(label, 0) + 1

    if not counts:
        return ""

    return max(counts, key=counts.get)


def canonicalize_script(value) -> str:
    """Normalise a *source-provided* script value to a standard label.

    Verify-then-process:
      1. already a standard label (or a known variant / ISO 15924 code)
         -> return the canonical label, casing fixed.
      2. not a label, but the value is itself written in a non-Latin script
         (an original-script name landed in this field) -> detect from its
         characters.
      3. otherwise -> "" so the derive step can fill it from the name instead.

    Case 3 deliberately rejects unknown Latin-only values: the English word for a
    script ("Arabic", "Farsi") is written in Latin letters, so guessing "Latin"
    from an unrecognised label would be wrong. Only genuinely non-Latin *text*
    is detected here; unknown labels are left empty for the derive step.
    """
    if value is None:
        return ""

    cleaned = str(value).strip()

    if not cleaned:
        return ""

    key = cleaned.lower().replace(" script", "").strip()

    if key in _CANONICAL_SCRIPTS:
        return _CANONICAL_SCRIPTS[key]

    if key in _SCRIPT_ALIASES:
        return _SCRIPT_ALIASES[key]

    detected = detect_script(cleaned)

    if detected and detected != "Latin":
        return detected

    return ""


def normalize_number(number) -> str:
    """Reduce an identifier to bare alphanumerics, uppercased.

    Source IDs arrive with spacing, hyphens, dots, slashes and stray quotes
    ("A-1234 / 56", 'AB.12"34'); those separators are cosmetic and differ
    between lists for the same document, so they defeat exact matching. We keep
    only A-Z and 0-9 and uppercase, the same shape ICAO 9303 machine-readable
    travel documents use for their zone. anyascii first folds any full-width or
    non-Latin digits/letters to ASCII before stripping.
    """
    if number is None:
        return ""

    romanized = to_english(number)
    return re.sub(r"[^A-Za-z0-9]", "", romanized).upper()


# =========================================================
# COUNTRY NAME -> ISO2
# =========================================================

# The picklist is the authority on which ISO2 codes are allowed. We resolve a
# free-text country name to a code, then only accept it if it is in this set;
# an unresolved or out-of-set name yields "" rather than a guess.
_RULES_DIR = Path(__file__).resolve().parent.parent / "data" / "rules"
_PICKLIST_FILE = _RULES_DIR / "pickLists.xlsx"
_VALID_ISO2 = None

# Sanctions lists write country names in forms pycountry cannot resolve on its
# own: parenthetical/qualified spellings, historical names, and ambiguous short
# forms (Congo the country vs Congo the DRC). Keys are the *cleaned, uppercased*
# name (see _clean_country_name). Extend this as unresolved names surface.
_COUNTRY_ALIASES = {
    "DEMOCRATIC REPUBLIC OF THE CONGO": "CD",
    "CONGO, DEMOCRATIC REPUBLIC OF": "CD",
    "CONGO DEMOCRATIC REPUBLIC OF": "CD",
    "DR CONGO": "CD",
    "DEMOCRATIC REPUBLIC OF CONGO": "CD",
    "ZAIRE": "CD",
    "CONGO": "CG",
    "REPUBLIC OF THE CONGO": "CG",
    "CONGO REPUBLIC OF": "CG",
    "ST. LUCIA": "LC",
    "TAIWAN- CHINA": "TW",
    "TAIPEI CHINA": "TW",
    "HONG KONG SAR CHINA": "HK",
    "HONG KONG SAR, CHINA": "HK",
    "TURKEY": "TR",
    "REPUBLIC OF KOSOVO": "XK",
    "KOSOVO": "XK",
    "GUINÉE CONAKRY": "GN",
    "IRAN": "IR",
    "SYRIA": "SY",
    "REPUBLIC OF LEBANON": "LB",
    "PALESTINE": "PS",
    "PALESTINIAN": "PS",
    "PALESTINIAN TERRITORY": "PS",
    "PALESTINIAN TERRITORY, OCCUPIED": "PS",
    "STATE OF PALESTINE": "PS",
    "NORTH KOREA": "KP",
    "SOUTH KOREA": "KR",
    # Historical: the union dissolved in 2006; Serbia is the successor state.
    "SERBIA AND MONTENEGRO": "RS",
}


def _load_valid_iso2() -> set:
    """The set of ISO2 codes the picklist permits (Countries.Country), cached."""
    global _VALID_ISO2

    if _VALID_ISO2 is None:
        df = pd.read_excel(_PICKLIST_FILE)
        mask = df["Path"].astype(str).str.strip() == "Countries.Country"

        _VALID_ISO2 = {
            str(v).strip().upper()
            for v in df.loc[mask, "Value"].dropna()
            if str(v).strip()
        }

    return _VALID_ISO2


def _clean_country_name(name: str) -> str:
    """Drop parentheticals and stray punctuation so both the alias lookup and
    pycountry see a tidy name: "Iran (Islamic Republic of)" -> "Iran"."""
    cleaned = re.sub(r"\(.*?\)", " ", str(name)).replace("’", "'")
    cleaned = re.sub(r"\s+", " ", cleaned).strip().strip(",.").strip()
    return cleaned


@lru_cache(maxsize=None)
def _pycountry_iso2(name: str):
    """Exact lookup first, then fuzzy; None if pycountry can't decide (cached per name)."""
    if not name:
        return None

    try:
        return pycountry.countries.lookup(name).alpha_2
    except LookupError:
        pass

    try:
        return pycountry.countries.search_fuzzy(name)[0].alpha_2
    except Exception:
        return None


def country_code_to_name(code, valid_codes=None) -> str:
    """Resolve an allowed ISO2 code exactly; never infer a country from text."""
    if not isinstance(code, str):
        return ""

    code = code.strip().upper()
    if len(code) != 2:
        return ""

    if valid_codes is None:
        valid_codes = _load_valid_iso2()
    if code not in valid_codes:
        return ""

    country = pycountry.countries.get(alpha_2=code)
    return country.name if country is not None else ""


def country_to_iso2(name, valid_codes=None) -> str:
    """Resolve a free-text country name to a picklist-valid ISO2 code, or "".

    Order: reject collapsed multi-country strings -> curated alias table ->
    pycountry (exact then fuzzy) -> validate against the picklist. Anything that
    does not land on an allowed code returns "" so we never emit a guessed or
    non-standard code.
    """
    if name is None:
        return ""

    raw = str(name).strip()

    if not raw:
        return ""

    # e.g. "['Central African Republic', 'Chad']" — two nationalities collapsed
    # into one string upstream. We can't pick one code; leave it for the mapping
    # fix that should split them into separate Countries[] entries.
    if raw.startswith("["):
        return ""

    if valid_codes is None:
        valid_codes = _load_valid_iso2()

    cleaned = _clean_country_name(raw)

    code = _COUNTRY_ALIASES.get(cleaned.upper())

    if code is None:
        code = _pycountry_iso2(raw) or _pycountry_iso2(cleaned)

    if code and code.upper() in valid_codes:
        return code.upper()

    return ""
