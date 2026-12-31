import pandas as pd
import json
import html
from copy import deepcopy
from datetime import date, datetime
import re
import unicodedata
from transforms.post_normalization.dateResolver import MAX_YEAR

import logging


from transforms.post_normalization.dateResolver import (
    parse_date_string,
    resolve_dates,
    read_day,
    read_month,
    read_year,
)
from transforms.searchEnrichment import (
    clean_person_name_for_search,
    normalize_text,
    tokenize,
    phonetic_key,
    detect_script,
    canonicalize_script,
    country_to_iso2,
    country_code_to_name,
    normalize_number,
)

logger = logging.getLogger(__name__)

def empty_dependency_handler(entity, rule, config=None):
    condition_path = rule["condition_path"]
    target_path = rule["target_path"]
    value = rule["value"]

    src_list_name = condition_path.split("[]")[0].strip(".")
    tgt_list_name = target_path.split("[]")[0].strip(".")

    src_key = condition_path.split("[]")[1].strip(".")
    tgt_key = target_path.split("[]")[1].strip(".")

    if src_list_name not in entity or tgt_list_name not in entity:
        return

    src_list = entity[src_list_name]
    tgt_list = entity[tgt_list_name]

    max_len = max(len(src_list), len(tgt_list))

    while len(src_list) < max_len:
        src_list.append({})

    while len(tgt_list) < max_len:
        tgt_list.append({})

    for i in range(max_len):
        if src_list[i].get(src_key) in [None, ""]:
            tgt_list[i][tgt_key] = value

    entity[src_list_name] = src_list
    entity[tgt_list_name] = tgt_list


def _iso_or_blank(text, date_order, *, allow_extended_years=False):
    if allow_extended_years:
        raw = str(text or "").strip()

        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
            try:
                candidate = date.fromisoformat(raw)
            except ValueError:
                pass
            else:
                if candidate.year > MAX_YEAR:
                    return candidate.isoformat()

    parsed = parse_date_string(text, date_order)

    if parsed and parsed[0] and parsed[1] and parsed[2]:
        return f"{parsed[0]}-{parsed[1]}-{parsed[2]}"

    if not parsed:
        return ""

    return None

def date_normalization_handler(entity, rule, config=None):
    # If a DATE_NORMALIZATION rule is running then date_order genuinely
    # decides how ambiguous dates read (03/04 as 3 Apr under DMY vs 4 Mar
    # under MDY), so a missing order is an error, not a thing to guess.
    if not config or "date_order" not in config:
        raise ValueError(
            "DATE_NORMALIZATION rule requires 'date_order' in config "
            "(e.g. 'DMY' or 'MDY'); none was provided."
        )

    date_order = config["date_order"]

    # Scalar-leaf mode: when ``value`` names ``leaves=``, reformat those flat
    # date-string leaves on each element of the ``condition_path`` array to one
    # ISO shape using the same resolver, e.g. Measures[].EffectiveDate/EndDate.
    # This reuses the date resolver rather than adding a second date handler.
    leaves = [
        leaf.strip()
        for leaf in _parse_kv(rule.get("value")).get("leaves", "").split(",")
        if leaf.strip()
    ]

    if leaves:
        array_name = str(rule["condition_path"]).split("[]")[0].strip(". ")
        items = entity.get(array_name)

        if not isinstance(items, list):
            return

        for item in items:
            if not isinstance(item, dict):
                continue

            for leaf in leaves:
                if leaf not in item:
                    continue

                # Only a whole date earns an ISO value (the resolver's own rule);
                # a non-date (empty, junk, PERMANENT) is blanked so a permanent
                # measure reads as "no end", partial dates are left as written.
                iso = _iso_or_blank(
                    item.get(leaf),
                    date_order,
                    allow_extended_years=(leaf == "EndDate"),
                )

                if iso is not None:
                    item[leaf] = iso

        return

    source_path = rule["condition_path"]

    if source_path not in entity:
        return

    values = entity.get(source_path)

    # Row-array mode (the original behaviour): resolve a whole Dates[]-style
    # array of date rows into normalised rows.
    if isinstance(values, list):
        entity[source_path] = resolve_dates(values, date_order)
        return

    # Top-level scalar mode: a flat date string field (e.g. DateAdded,
    # DateUpdated) reformatted to one ISO shape by the same resolver rules.
    if isinstance(values, str) and values.strip():
        iso = _iso_or_blank(values, date_order)

        if iso is not None:
            entity[source_path] = iso


def date_component_handler(entity, rule, config=None):
    """Normalize standalone day/month/year leaves on an array (e.g. Occupations[]
    Since/To parts) via the resolver's read_day/read_month/read_year."""
    array_name = str(rule["condition_path"]).split("[]")[0].strip(". ")
    items = entity.get(array_name)

    if not isinstance(items, list):
        return

    readers = {"day": read_day, "month": read_month, "year": read_year}
    spec = _parse_kv(rule.get("value"))

    for mode, reader in readers.items():
        leaves = [
            leaf.strip()
            for leaf in spec.get(mode, "").split(",")
            if leaf.strip()
        ]

        for item in items:
            if not isinstance(item, dict):
                continue

            for leaf in leaves:
                if leaf not in item:
                    continue

                item[leaf] = reader(item.get(leaf))


def date_assumption_to_occupation_handler(entity, rule, config=None):
    """Copy a clearly labelled appointment/assumption date to occupations.

    The source text remains in ``Comments``.  This rule only adds structured
    ``SinceDay/SinceMonth/SinceYear`` values when a comment contains the
    configured label and the occupation does not already publish those parts.
    Parsing is delegated to the shared date resolver so this does not create a
    second date grammar for post-normalization.
    """
    source_path = str(rule.get("condition_path") or "Comments[].Text")
    source_list, _, source_leaf = source_path.partition("[]")
    source_leaf = source_leaf.lstrip(".") or "Text"
    target_path = str(rule.get("target_path") or "Occupations[]")
    target_list = target_path.split("[]", 1)[0].strip(".")

    comments = entity.get(source_list)
    occupations = entity.get(target_list)
    if not isinstance(comments, list) or not isinstance(occupations, list):
        return

    pattern = str(rule.get("value") or "").strip()
    if not pattern:
        pattern = (
            r"Date of Assumption to Office:\s*"
            r"(?:Appointment Date:\s*)?"
            r"(\d{1,2}\s+[A-Za-z]+\s+\d{4}|"
            r"[A-Za-z]+\s+\d{1,2},\s*\d{4})"
        )

    date_order = (config or {}).get("date_order", "DMY")
    for comment in comments:
        if not isinstance(comment, dict):
            continue
        text = comment.get(source_leaf)
        if not isinstance(text, str):
            continue
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if not match:
            continue
        date_text = next((group for group in match.groups() if group), match.group(0))
        parsed = parse_date_string(date_text, date_order)
        if not parsed:
            continue
        year, month, day, _ = parsed
        day, month, year = read_day(day), read_month(month), read_year(year)
        if not (day and month and year):
            continue
        for occupation in occupations:
            if not isinstance(occupation, dict):
                continue
            if not occupation.get("SinceDay"):
                occupation["SinceDay"] = day
            if not occupation.get("SinceMonth"):
                occupation["SinceMonth"] = month
            if not occupation.get("SinceYear"):
                occupation["SinceYear"] = year
        return


def normalize_body_text_handler(entity, rule, config=None):
    """Clean mapped plain text consistently, preserving the original source body."""

    content = entity.get("Content")

    if not isinstance(content, dict):
        return

    if "BodyText" not in content:
        return

    body_text = content.get("BodyText")

    if body_text is None:
        return

    if not isinstance(body_text, str):
        raise TypeError(
            "Content.BodyText must be a string or None."
        )

    # Normalize Unicode characters.
    normalized_text = unicodedata.normalize("NFC", body_text)

    # Normalize special spaces and line endings.
    normalized_text = (
        normalized_text
        .replace("\xa0", " ")
        .replace("\u200b", "")
        .replace("\ufeff", "")
        .replace("\u2028", "\n")
        .replace("\u2029", "\n")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )

    # Remove additional horizontal whitespace without removing paragraphs.
    lines = [
        re.sub(r"[ \t]+", " ", line).strip()
        for line in normalized_text.split("\n")
    ]

    normalized_text = "\n".join(lines)

    # Keep at most one empty line between paragraphs.
    normalized_text = re.sub(r"\n{3,}", "\n\n", normalized_text)

    content["BodyText"] = normalized_text.strip()


def deduplicate_all_arrays_handler(entity, rule, config=None):

    def make_hashable(value):
        if isinstance(value, dict):
            return tuple(
                sorted(
                    (k, make_hashable(v))
                    for k, v in value.items()
                )
            )

        if isinstance(value, list):
            return tuple(make_hashable(v) for v in value)

        return value

    def deduplicate(value):
        if isinstance(value, dict):
            return {
                k: deduplicate(v)
                for k, v in value.items()
            }

        if isinstance(value, list):
            result = []
            seen = set()

            for item in value:
                cleaned_item = deduplicate(item)
                item_key = make_hashable(cleaned_item)

                if item_key in seen:
                    continue

                seen.add(item_key)
                result.append(cleaned_item)

            return result

        return value

    cleaned = deduplicate(deepcopy(entity))

    entity.clear()
    entity.update(cleaned)


# The search-support transforms a SEARCH_ENRICH rule can apply. Keyed by the
# rule's ``action`` column so one handler covers Normalized_*, Search_Tokens and
# Phonetic_Key without a handler each.
_SEARCH_TRANSFORMS = {
    "NORMALIZE": normalize_text,
    "TOKENIZE": tokenize,
    "PHONETIC": phonetic_key,
    "SCRIPT": detect_script,
    "CANONICAL_SCRIPT": canonicalize_script,
    "COUNTRY_CODE": country_to_iso2,
    "COUNTRY_NAME": country_code_to_name,
    "NORMALIZE_NUMBER": normalize_number,
}


def _split_array_path(path):
    """Split "Names[].Name" into ("Names", "Name").

    Both the source (``condition_path``) and target (``target_path``) of a
    SEARCH_ENRICH rule name a leaf inside the same array, e.g. the name lives at
    ``Names[].Name`` and its normalized form at ``Names[].Normalized_Name``.
    """
    left, _, right = str(path).partition("[]")
    return left.strip(". "), right.strip(". ")


def search_enrich_handler(entity, rule, config=None):
    """Fill a computed search field on every element of an array.

    Reads the source leaf named by ``condition_path`` (e.g. Names[].Name) and
    writes ``target_path``'s leaf (e.g. Names[].Normalized_Name) with the
    transform named in ``action``. When ``condition`` is "IF_EMPTY" an element
    that already carries a value (e.g. a Language the source provided) is left
    untouched; otherwise the computed value always wins, since these fields have
    no meaning except as a fresh derivation of the source text.
    """
    source_list, source_leaf = _split_array_path(rule["condition_path"])
    target_list, target_leaf = _split_array_path(rule["target_path"])

    action = str(rule.get("action") or "").strip().upper()
    transform = _SEARCH_TRANSFORMS.get(action)

    if transform is None:
        return

    only_if_empty = (
        str(rule.get("condition") or "").strip().upper() == "IF_EMPTY"
    )

    items = entity.get(source_list)

    if not isinstance(items, list):
        return

    for item in items:
        if not isinstance(item, dict):
            continue

        if only_if_empty and item.get(target_leaf) not in (None, "", [], {}):
            continue

        value = item.get(source_leaf)
        # Search fields for people share the same cleaned input. Keep all
        # published names and non-person entities unchanged.
        if (
            str(entity.get("EntityType") or "").casefold() == "individual"
            and (source_list, source_leaf) in {("Names", "Name"), ("Aliases", "Alias")}
            and target_list == source_list
            and action in {"NORMALIZE", "TOKENIZE", "PHONETIC"}
        ):
            value = clean_person_name_for_search(value)
        item[target_leaf] = transform(value)


def enum_normalize_handler(entity, rule, config=None):
    """Rewrite a canonical enum leaf using a ``word=value`` table.

    For every element of the array named by ``condition_path`` (e.g.
    Dates[].IsApproximate), map the leaf's raw word to the value listed in the
    rule's ``value`` cell (``exact=false|approximately=true|...``) and write it
    to ``target_path``. Matching is case-insensitive, so "EXACT" reads like
    "exact"; a word the table does not list is left unchanged.
    """
    source_list, source_leaf = _split_array_path(rule["condition_path"])

    target_path = str(rule.get("target_path") or "").strip()
    target_leaf = (
        _split_array_path(target_path)[1] if target_path else source_leaf
    )

    mapping = {}
    for pair in str(rule.get("value") or "").split("|"):
        if "=" not in pair:
            continue
        word, result = pair.split("=", 1)
        mapping[word.strip().lower()] = result.strip()

    items = entity.get(source_list)
    if not isinstance(items, list):
        return

    for item in items:
        if not isinstance(item, dict):
            continue

        raw = item.get(source_leaf)
        key = "" if raw is None else str(raw).strip().lower()

        if key in mapping:
            item[target_leaf] = mapping[key]


def _parse_kv(text):
    """Parse a ``key=value|key=value`` config string into a dict.

    Keys are lowercased; values are kept as written (trailing spaces and commas
    matter to some options, so only the key side is normalized).
    """
    result = {}
    for part in str(text or "").split("|"):
        if "=" not in part:
            continue
        name, raw = part.split("=", 1)
        result[name.strip().lower()] = raw
    return result


def _as_date(text, date_order):
    """Turn a source date string into a ``date`` for comparison, or None.

    Reuses the project's date reader so ``date_order`` (DMY/MDY/YMD) is honoured
    and only the formats the pipeline already understands are accepted. A value
    that carries no date -- empty, junk, or an open-ended marker like
    ``"PERMANENT"`` -- returns None, which the caller reads as "no bound".
    A day/month the source omits defaults to the 1st so a year- or month-only
    date still compares.
    """
    parsed = parse_date_string(text, date_order)
    if not parsed:
        return None

    year, month, day, _approx = parsed
    try:
        return date(int(year), int(month or 1), int(day or 1))
    except (TypeError, ValueError):
        return None


def date_window_status_handler(entity, rule, config=None):
    """Set a measure's Status from its own start/end date window -- every list.

    Global (no list scoping). For each element of the ``condition_path`` array it
    reads the start leaf (``condition_path``) and the ``EndDate`` leaf, and writes
    the status leaf (``target_path``):

      * a Status already set (by mapping or the source) is left alone;
      * an open-ended Duration marker (Ongoing, Permanent, Indefinitely,
        Until Further Notice) -- in force regardless of dates    -> Active;
      * a start that has passed AND an end still ahead           -> Active;
      * any other date signal (past end, not-yet-begun, or a
        start with no end and no marker)                         -> Unknown;
      * no usable dates and no marker                            -> left blank.

    We never infer Inactive from dates: a missing or lapsed end does not prove
    the measure ended, and screening must not silently deactivate a record. Only
    a positive signal -- a live window or an open-ended marker -- yields Active.

    **Category override (config-driven, general).** A record the source has
    suspended/removed is inside its window (dates alone would say Active) but must
    read Inactive. When the record carries an ``additionalInfo[]`` entry whose
    ``Type`` == ``hold_type`` and whose ``Value`` is one of ``hold_values``, every
    element is forced to ``hold_status``. No list names appear here -- which
    signal means what is entirely data, so any list opts in with its own values.

    ``value`` config (``|`` separated, all optional):

        active=Active | unknown=Unknown
        | active_markers=Ongoing,Permanent,Indefinitely,Until Further Notice
        | hold_type=Category | hold_values=TEMPORARY_REMOVED_BLACKLISTED_ENTITIES
        | hold_status=Inactive
    """
    cfg = _parse_kv(rule.get("value"))

    array_name, start_leaf = _split_array_path(rule["condition_path"])
    _, status_leaf = _split_array_path(rule["target_path"])

    end_leaf = "EndDate"
    duration_leaf = "Duration"
    active_label = cfg.get("active", "Active").strip()
    unknown_label = cfg.get("unknown", "Unknown").strip()
    active_markers = {
        marker.strip().lower()
        for marker in cfg.get(
            "active_markers",
            "Ongoing,Permanent,Indefinitely,Until Further Notice",
        ).split(",")
        if marker.strip()
    }

    date_order = (config or {}).get("date_order", "DMY")
    today = datetime.now().date()

    items = entity.get(array_name)
    if not isinstance(items, list):
        return

    hold_status = _hold_override(entity, cfg)

    for item in items:
        if not isinstance(item, dict):
            continue

        # 1. Respect a status mapping or the source already decided.
        if str(item.get(status_leaf) or "").strip():
            continue

        # 2. A category hold (e.g. temporarily removed) overrides the dates.
        if hold_status is not None:
            item[status_leaf] = hold_status
            continue

        # 3. An open-ended duration marker means in force, whatever the dates.
        if str(item.get(duration_leaf) or "").strip().lower() in active_markers:
            item[status_leaf] = active_label
            continue

        # 4. Otherwise derive it from the measure's own date window.
        start = _as_date(item.get(start_leaf), date_order)
        end = _as_date(item.get(end_leaf), date_order)

        # Nothing to reason from -> leave it blank rather than guess.
        if start is None and end is None:
            continue

        begun = start is not None and today >= start
        within_window = end is not None and today <= end

        item[status_leaf] = (
            active_label if (begun and within_window) else unknown_label
        )


def _hold_override(entity, cfg):
    """Return the forced status when a record is on a category hold, else None.

    Reads the canonical ``additionalInfo[]`` for an entry whose ``Type`` matches
    ``hold_type`` and whose ``Value`` is in ``hold_values``; such a record is
    treated as suspended/removed and every measure takes ``hold_status``. Driven
    entirely by the rule's config, so it is general -- any list opts in.
    """
    hold_type = cfg.get("hold_type", "").strip()
    hold_status = cfg.get("hold_status", "").strip()
    hold_values = {
        value.strip()
        for value in cfg.get("hold_values", "").split(",")
        if value.strip()
    }

    if not (hold_type and hold_status and hold_values):
        return None

    for info in entity.get("additionalInfo") or []:
        if not isinstance(info, dict):
            continue
        if str(info.get("Type") or "").strip() == hold_type and (
            str(info.get("Value") or "").strip() in hold_values
        ):
            return hold_status

    return None


def _strip_html(value):
    """Decode entities, strip markup and invisible artifacts, and normalize spaces."""
    if not isinstance(value, str):
        return value

    unescaped = html.unescape(value)
    without_tags = re.sub(r"<[^>]+>", " ", unescaped)
    without_formatting = without_tags.replace("\u200b", "").replace("\ufeff", "")
    collapsed = re.sub(r"\s+", " ", without_formatting)
    return collapsed.strip()


def _sanitize_url(value):
    """Decode HTML and remove markup without changing whitespace inside a URL."""
    unescaped = html.unescape(value)
    without_tags = re.sub(r"<[^>]+>", " ", unescaped)
    return without_tags.replace("\u200b", "").replace("\ufeff", "").strip()


def sanitize_html_handler(entity, rule, config=None):
    """Strip HTML from a free-text leaf: every element of an array
    (``Comments[].text``) or a single nested field (``Content.Title``).

    Reads the array leaf named by ``condition_path`` (e.g. Comments[].text) and
    rewrites each element's value with the markup removed. Generic across all
    lists -- any source that leaks HTML into a text field is cleaned here, with
    no per-source branch. Targeted at named free-text paths only, so structured
    fields (identifiers, dates, numbers) are never touched. Runs before
    DEDUPLICATE so two texts that differ only in markup collapse to one.
    """
    path = str(rule["condition_path"])
    use_url_cleanup = bool(
        config and config.get("preserve_url_whitespace")
        and path in {"Attachments[].URL", "URLs[].URL"}
    )
    clean_value = _sanitize_url if use_url_cleanup else _strip_html
    if "[]" not in path:
        parent_key, _, leaf = path.rpartition(".")
        parent = entity.get(parent_key) if parent_key else entity
        if isinstance(parent, dict) and isinstance(parent.get(leaf), str):
            parent[leaf] = clean_value(parent[leaf])
        return

    source_list, source_leaf = _split_array_path(path)

    items = entity.get(source_list)
    if not isinstance(items, list):
        return

    for item in items:
        if not isinstance(item, dict):
            continue

        value = item.get(source_leaf)
        if isinstance(value, str):
            item[source_leaf] = clean_value(value)


HANDLERS = {
    "EMPTY_DEPENDENCY": empty_dependency_handler,
    "DATE_NORMALIZATION": date_normalization_handler,
    "DATE_TO_OCCUPATION_START": date_assumption_to_occupation_handler,
    "ENUM_NORMALIZE": enum_normalize_handler,
    "DATE_WINDOW_STATUS": date_window_status_handler,
    "SANITIZE_HTML": sanitize_html_handler,
    "NORMALIZE_BODY_TEXT": normalize_body_text_handler,
    "SEARCH_ENRICH": search_enrich_handler,
    "DEDUPLICATE_ALL_ARRAYS": deduplicate_all_arrays_handler,
    "DATE_COMPONENT_NORMALIZE": date_component_handler,
}


class PostNormalizationEngine:

    def __init__(self, rules_df: pd.DataFrame, config: dict):
        self.rules_df = rules_df
        self.rules = [rule for _, rule in rules_df.iterrows()]

        # Carries per source settings such as date_order, so a handler
        # can read a date the way the list that published it writes them.
        # Required rather than optional: a silent default here is what let
        # a caller drop the config and fall back to DMY without noticing.
        self.config = config

    def post_normalize_record(self, record):
        entity = deepcopy(record)

        for rule in self.rules:
            rule_type = rule["rule_type"]
            handler = HANDLERS.get(rule_type)

            if handler:
                handler(entity, rule, self.config)

        return entity

    def run_post_normalization(self, jsonl_data):
        return [
            self.post_normalize_record(record)
            for record in jsonl_data
        ]


def load_jsonl(path):
    data = []

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            data.append(json.loads(line))

    return data


def save_jsonl(data, path):
    with open(path, "w", encoding="utf-8") as f:
        for item in data:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")


def post_normalize_record(record, rules_df, config):
    engine = PostNormalizationEngine(rules_df, config)
    return engine.post_normalize_record(record)


def run_post_normalization(jsonl_data, rules_df, config):
    engine = PostNormalizationEngine(rules_df, config)
    return engine.run_post_normalization(jsonl_data)
