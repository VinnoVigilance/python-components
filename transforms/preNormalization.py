import html
import json
import re
from datetime import datetime
import pandas as pd
import pycountry
from pathlib import Path
from copy import deepcopy
from inscriptis import get_annotated_text, get_text
from inscriptis.model.config import ParserConfig


# =========================================================
# Handlers
# =========================================================

class BaseHandler:

    def normalize(self, value, rule):

        raise NotImplementedError


class DesignationNamesHandler(BaseHandler):
    """Parse name cells with AKA/former names and dated alias amendments.

    Opt-in through a workbook rule. The raw cell must be preserved by using
    target_field. Em dashes delimit amendments; en dashes can belong to names.
    Unrecognised amendment syntax raises instead of silently losing history.
    """

    def normalize(self, value, rule):
        if not isinstance(value, str) or not value.strip():
            return value

        sections = re.split(r"\s*—\s*", value.strip())
        base = sections[0].strip()
        aliases = []

        def add_alias(name, kind="AKA", note=""):
            name = name.strip()
            if not name:
                raise ValueError("Designation contains an empty alias")
            for item in aliases:
                if item["value"].casefold() == name.casefold() and item["type"] == kind:
                    if note and note not in item["note"]:
                        item["note"] = "; ".join(filter(None, [item["note"], note]))
                    return
            aliases.append({"type": kind, "value": name, "note": note})

        # Source names use both comma-separated and inline AKA markers.
        parts = re.split(
            r"(?:,\s*|\s+)(?:a\.?\s*k\.?\s*a\.?|aka)\s+",
            base,
            flags=re.IGNORECASE,
        )
        base = parts[0]
        inline_aliases = parts[1:]
        parenthetical_or = re.fullmatch(
            r"(.+?)\s*\(([^()]*)\)\s+or\s+(.+)",
            base,
            flags=re.IGNORECASE,
        )
        parenthetical = re.fullmatch(r"(.+?)\s*\(([^()]*)\)\s*", base)
        if parenthetical_or:
            base, short_names, alternate_name = parenthetical_or.groups()
            base = base.strip()
            for name in re.split(r",\s*", short_names):
                add_alias(name)
            add_alias(alternate_name)
        elif parenthetical:
            base, text = parenthetical.groups()
            base = base.strip()
            former = re.match(r"formerly\s+(.+)", text, re.IGNORECASE)
            if former:
                add_alias(former.group(1), "Former Name")
            else:
                # Do not mistake dates or explanatory history for alias names.
                if re.search(r"\b(?:Amendment|\d{4})\b", text, re.IGNORECASE):
                    raise ValueError("Unsupported designation parenthetical: " + text)
                for name in re.split(r",\s*", text):
                    add_alias(name)
        elif "(" in base or ")" in base:
            raise ValueError("Unsupported designation parentheses: " + base)

        for name in inline_aliases:
            add_alias(name)

        primary_notes = []
        for section in sections[1:]:
            match = re.fullmatch(
                r"(.+?)\s+Amendments?\s*\(([A-Za-z]+\s+\d{1,2},\s+\d{4})\)",
                section.strip(),
            )
            if not match:
                raise ValueError("Unsupported designation amendment: " + section)
            names, published = match.groups()
            # Validate the date, but preserve the source's written form in notes.
            datetime.strptime(published, "%B %d, %Y")
            note = "Added to the designation by amendment published " + published + "."
            for name in re.split(r",\s*(?:and\s+)?|\s+and\s+", names):
                if name.strip().casefold() == base.casefold():
                    primary_notes.append("Designation amendment published " + published + ".")
                else:
                    add_alias(name, note=note)

        return {"primary_name": base, "primary_note": " ".join(primary_notes), "aliases": aliases}


def _merge_designation_aliases(normalized_value, normalized_json, source_path):
    """Merge source aliases into a designation_names parsed value.

    The source path is supplied by the workbook rule, keeping this behavior
    generic and usable by any list without source-specific code.
    """
    if not isinstance(normalized_value, dict) or not source_path:
        return normalized_value
    existing_values = []
    for _, _, existing in get_nested_values(normalized_json, source_path):
        if isinstance(existing, list):
            for item in existing:
                if isinstance(item, dict):
                    item = item.get("value", item.get("Alias", item.get("alias", "")))
                if item:
                    existing_values.append(str(item))
        elif isinstance(existing, dict):
            item = existing.get("value", existing.get("Alias", existing.get("alias", "")))
            if item:
                existing_values.append(str(item))
        elif isinstance(existing, str):
            existing_values.extend(x for x in re.split(r"\s*[/,]\s*", existing) if x.strip())
    aliases = normalized_value.setdefault("aliases", [])
    seen = {str(item.get("value", "")).casefold() for item in aliases if isinstance(item, dict)}
    for value in existing_values:
        value = value.strip()
        if value and value.casefold() not in seen:
            aliases.append({"type": "AKA", "value": value, "note": ""})
            seen.add(value.casefold())
    return normalized_value


class HtmlUnescapeHandler(BaseHandler):
    """Decode one HTML entity layer; use target_field to keep the original."""

    def normalize(self, value, rule):
        return html.unescape(value) if isinstance(value, str) else value


class HtmlToTextHandler(BaseHandler):
    """Convert HTML, optionally formatting configured attributed quotations."""

    def normalize(self, value, rule):
        if value is None:
            return None
        if not isinstance(value, str):
            raise TypeError("html_to_text requires a string or None")
        if not rule:
            return get_text(html.unescape(value))
        try:
            config = json.loads(rule)
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError("html_to_text normalization_rule must be blank or a JSON object") from exc
        if not isinstance(config, dict):
            raise ValueError("html_to_text normalization_rule must contain a JSON object")
        if not config:
            return get_text(html.unescape(value))
        unknown = set(config) - {
            "quotation_selectors", "attribution_pattern", "max_html_chars", "max_blocks"}
        if unknown:
            raise ValueError(f"Unknown html_to_text options: {sorted(unknown)}")
        selectors = config.get("quotation_selectors", [])
        if (not isinstance(selectors, list)
                or any(not isinstance(selector, str) or not selector.strip() for selector in selectors)):
            raise ValueError("quotation_selectors must be a list of nonempty strings")
        pattern = config.get("attribution_pattern")
        if selectors:
            if not isinstance(pattern, str) or not pattern:
                raise ValueError("attribution_pattern is required for quotation selectors")
            re.compile(pattern)
        max_html_chars = config.get("max_html_chars", 1_000_000)
        max_blocks = config.get("max_blocks", 100)
        if any(type(value) is not int or value < 1 for value in (max_html_chars, max_blocks)):
            raise ValueError("HTML preparation limits must be positive integers")

        if len(value) > max_html_chars:
            raise ValueError("HTML input exceeds max_html_chars")

        rendered = get_annotated_text(html.unescape(value), ParserConfig(
            annotation_rules={selector: ["quotation"] for selector in selectors}))
        text = rendered.get("text", "")
        containers = sorted(set(rendered.get("label", ())))
        if len(containers) > max_blocks:
            raise ValueError("HTML body exceeds max_blocks")
        parts, previous_end = [], 0
        for start, end, _ in containers:
            if start < previous_end:
                raise ValueError("Selected quotation containers overlap")
            block = "\n".join(line.strip() for line in text[start:end].strip().splitlines())
            attribution = re.search(pattern, block)
            if (not attribution or not block[:attribution.start()].strip()
                    or block[attribution.end():].strip()):
                raise ValueError("Selected quotation must end with a recognized attribution")
            statement = block[:attribution.start()].strip()
            signature = block[attribution.start():].strip()
            parts.extend((text[previous_end:start].rstrip(),
                          f"\n\n“{statement}”\n{signature}\n\n"))
            previous_end = end
        parts.append(text[previous_end:])
        return "".join(parts)


# =========================================================
# Enum Handler
# =========================================================

class EnumHandler(BaseHandler):

    """
    Replace or look up scalar values using CODE=value entries.

    For add_field, prefix the entries with source_key -> destination_key |.
    Enrichment preserves unmatched items and existing destination keys.
    """

    @staticmethod
    def parse_mapping(rule):
        mapping = {}

        for item in str(rule).split("|"):

            if "=" not in item:
                continue

            k, v = item.split("=", 1)

            mapping[k.strip()] = v.strip()

        return mapping

    def __init__(self, mode="replace"):
        self.mode = mode

    def normalize(self, value, rule):
        if self.mode == "add_field":
            return self._add_field(value, rule)

        if value is None:
            return None
        if self.mode == "lookup" and isinstance(value, (dict, list)):
            return None

        fallback = value if self.mode == "replace" else None
        return self.parse_mapping(rule).get(str(value).strip(), fallback)

    def _add_field(self, value, rule):
        """Add a mapped sibling field to each matching object."""
        fields, _, entries = rule.partition("|")
        source_key, _, destination_key = map(str.strip, fields.partition("->"))
        mapping = self.parse_mapping(entries)
        if not source_key or not destination_key or source_key == destination_key or not mapping:
            raise ValueError(
                "enum_add_field requires distinct source and destination keys and CODE=value entries"
            )

        def enrich(item):
            if not isinstance(item, dict) or destination_key in item:
                return item
            code = item.get(source_key)
            match = mapping.get(str(code).strip()) if code is not None else None
            if not match:
                return item
            return {**item, destination_key: match}

        if isinstance(value, list):
            return [enrich(item) for item in value]
        return enrich(value)


class RemoveListMarkersHandler(BaseHandler):
    
    def normalize(self, value, rule):

        if value is None:
            return value

        value = str(value)

        value = re.sub(r"\([a-zA-Z]\)\s*", "", value)

        return value.strip()


# =========================================================
# Before Parenthesis Handler
# =========================================================

class BeforeParenthesisHandler(BaseHandler):

    """
    Example:

    Listing Date (EO 14024 Directive 3):
    ->
    Listing Date
    """

    def normalize(self, value, rule):

        if value is None:

            return value

        value = str(value)

        value = value.split("(")[0]

        value = value.replace(":", "")

        return value.strip()
    
# =========================================================
# DATE
# =========================================================
    
class DateFormatHandler(BaseHandler):

    """
    Rule examples:

    MM/DD/YYYY
    DD/MM/YYYY
    """

    def normalize(self, value, rule):

        if value is None:
            return value

        value = str(value).strip()

        if not value:
            return value

        if not re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", value):
            return value

        first, second, year = value.split("/")

        first = int(first)
        second = int(second)

        rule = str(rule).strip().upper()

        # MM/DD/YYYY
        if rule == "MM/DD/YYYY":
            month = first
            day = second

        # DD/MM/YYYY
        elif rule == "DD/MM/YYYY":
            day = first
            month = second

        else:
            return value

        return f"{year}-{month:02}-{day:02}"


# =========================================================
# Regex Extract Handler
# =========================================================

class RegexExtractHandler(BaseHandler):

    """
    Pull a value out of free text using a regex written in the rule cell.

    If the regex has a capture group, group(1) is returned; otherwise the
    whole match. No match returns "". Generic -- any list can point this at
    any field with any regex; nothing here is list-specific.

    Example (SECO vessels):

    field "Other information" = "IMO number: 9037123"
    rule  = (?i)IMO\\s*Numbe?r?\\D*(\\d+)
    ->
    "9037123"
    """

    @staticmethod
    def _find_matches(value, rule):

        if value is None:
            return []

        return [
            match.group(1) if match.groups() else match.group(0)
            for match in re.finditer(str(rule), str(value))
        ]

    def normalize(self, value, rule):

        matches = self._find_matches(value, rule)

        return matches[0] if matches else ""


class RegexExtractAllHandler(RegexExtractHandler):

    """
    Like RegexExtractHandler, but keeps every match instead of only the
    first, returning a list. Reuses the same matching logic -- pair it with
    the engine's optional target_field column so the list lands on a new
    field instead of overwriting the field it was read from.

    A list input is processed recursively and all matches are collected in
    one flat list. This lets a second rule extract values from multiple text
    sections produced by a first rule. Scalar inputs keep their original
    matching behavior.

    Example (DTI-FTEB press releases):

    field "content.rendered" = '<p><img src="a.jpg"></p><p><img src="b.png"></p>'
    rule  = <img[^>]+src="([^"]+)"
    ->
    ["a.jpg", "b.png"]
    """

    def normalize(self, value, rule):

        # A previous rule may have extracted several text sections. Apply
        # this rule to every section and collect matches without serializing
        # the Python list into text. String inputs retain the original path.
        if isinstance(value, list):
            return [
                match
                for item in value
                for match in self.normalize(item, rule)
            ]

        return self._find_matches(value, rule)


# =========================================================
# Split Pattern Handler
# =========================================================

class SplitPatternHandler(BaseHandler):

    """
    Split one field into a list of objects, one per line, parsing each line with
    a **named-group regex** taken from the rule cell. Every named group becomes a
    key on the object, so a field that packs several structured values (a name
    and its language, a code and its description, ...) is unpacked into proper
    per-entry fields the mapper can then ``path_expand``.

    Generic on purpose -- nothing here is list-specific. A new "text (tag)" style
    field is handled by writing a new regex in the rule cell, never new code.

    Conventions:

      * The field is split on line breaks; every match found on each non-empty
        line becomes an entry, so one line can yield several objects.
      * A named group whose name starts with ``_`` is matched but **discarded**
        (use it to swallow a redundant fragment without emitting it).
      * A line that does not match is emitted as ``{first_key: line}`` so nothing
        is silently lost.

    Example -- SECO spelling variants, rule cell:

        (?P<name>.+?)(?P<_translit>(?<=[^\\x00-\\x7F])\\s+[A-Za-z][A-Za-z0-9 .,'’-]*)?\\s*\\((?P<language>[^()]+)\\)\\s*$

    turns

        "عبد الله محمد رجب عبد الرحمن Mohamed Ragab Abdel Rahman (Arabic)"

    into

        {"name": "عبد الله محمد رجب عبد الرحمن", "language": "Arabic"}

    The ``_translit`` group swallows the trailing Latin run (a partial copy of
    the Primary Name), but only when it follows a non-ASCII character -- so a
    genuinely Latin variant is kept whole.
    """

    def normalize(self, value, rule):

        if not isinstance(value, str):
            return value

        try:
            regex = re.compile(str(rule))
        except re.error:
            return value

        # Emit named groups in the order declared, minus the discard (_) groups.
        keys = sorted(regex.groupindex, key=regex.groupindex.get)

        keys = [key for key in keys if not key.startswith("_")]

        if not keys:
            return value

        results = []

        for line in value.splitlines():

            line = line.strip()

            if not line:
                continue

            matches = list(regex.finditer(line))

            if matches:

                for match in matches:

                    obj = {}

                    for key in keys:
                        captured = match.group(key)
                        obj[key] = captured.strip() if captured else ""

                    results.append(obj)

            else:

                # Unmatched line: keep it whole under the first field.
                results.append({keys[0]: line})

        return results


# =========================================================
# Flatten Dict Handler
# =========================================================

class FlattenDictHandler(BaseHandler):

    """
    Turn a ``{key: value}`` object into a flat string, or a list of strings,
    so downstream mapping handlers (which cannot read a dict's key/value pairs)
    can consume it. General: any source whose field is a code->description map
    (e.g. GPPB ``offenses`` = ``{"14": "Failure...", "16": "Unsatisfactory..."}``)
    reuses this by pointing a rule at that field.

    Rule cell is an optional ``|``-separated config; every part is optional:

        format={key}: {value}   template for each entry ({key}/{value} are
                                replaced literally; default "{key}: {value}")
        sep=;                   joiner between entries in string mode; supports
                                \\n and \\t (default "; ")
        mode=string             "string" -> one joined string (map with `path`);
                                "list"   -> a list of strings (map with
                                            `list_expand`, one object per entry)

    Examples (rule -> output for {"14": "Failure...", "16": "Unsatisfactory..."}):

        (empty)              -> "14: Failure...; 16: Unsatisfactory..."
        mode=list            -> ["14: Failure...", "16: Unsatisfactory..."]
        format={value}|sep=\\n -> "Failure...\\nUnsatisfactory..."

    Anything that is not a dict is returned unchanged, so a rule aimed at a
    field that is occasionally already a string/None is safe.
    """

    def normalize(self, value, rule):

        if not isinstance(value, dict):
            return value

        template = "{key}: {value}"
        separator = "; "
        mode = "string"

        for part in str(rule or "").split("|"):

            if "=" not in part:
                continue

            name, raw = part.split("=", 1)
            name = name.strip().lower()

            if name == "format":
                template = raw
            elif name == "sep":
                separator = raw.replace("\\n", "\n").replace("\\t", "\t")
            elif name == "mode":
                mode = raw.strip().lower()

        items = [
            template
            .replace("{key}", "" if key is None else str(key))
            .replace("{value}", "" if val is None else str(val))
            for key, val in value.items()
        ]

        if mode == "list":
            return items

        return separator.join(items)


# =========================================================
# Language Name Handler
# =========================================================

class FirstNonEmptyHandler(BaseHandler):

    """Choose the first populated path in a ``|``-separated priority list.

    The input must be an object. Paths are relative to that object; a rule
    whose field is "$" reads the whole record. Always use target_field
    to preserve the input object.
    Only structural emptiness is tested. Placeholder words remain available
    for the existing mapping cleanup. False and zero are real values.
    """

    def normalize(self, value, rule):
        if not isinstance(value, dict):
            return ""

        paths = [part.strip() for part in str(rule or "").split("|")
                 if part.strip()]
        if not paths:
            raise ValueError("first_non_empty requires at least one field path")

        for path in paths:
            for _, _, candidate in get_nested_values(value, path):
                if candidate is None:
                    continue
                if isinstance(candidate, str) and not candidate.strip():
                    continue
                if isinstance(candidate, (list, dict)) and not candidate:
                    continue
                return candidate

        return ""


class LanguageNameHandler(BaseHandler):

    """Resolve an ISO 639-2 language code (e.g. FRE) to its English name via
    pycountry; an unresolvable code is left unchanged."""

    def normalize(self, value, rule):

        if value is None:
            return value

        try:
            return pycountry.languages.lookup(str(value).strip()).name
        except LookupError:
            return value


# =========================================================
# Handler Registry
# =========================================================

HANDLERS = {
    "designation_names": DesignationNamesHandler(),
    "html_unescape": HtmlUnescapeHandler(),
    "html_to_text": HtmlToTextHandler(),
    "enum": EnumHandler(),
    "enum_lookup": EnumHandler(mode="lookup"),
    "enum_add_field": EnumHandler(mode="add_field"),
    "before_parenthesis": BeforeParenthesisHandler(),
    "remove_list_markers": RemoveListMarkersHandler(),
    "date_format": DateFormatHandler(),
    "regex_extract": RegexExtractHandler(),
    "regex_extract_all": RegexExtractAllHandler(),
    "split_pattern": SplitPatternHandler(),
    "flatten_dict": FlattenDictHandler(),
    "language_name": LanguageNameHandler(),
    "first_non_empty": FirstNonEmptyHandler(),
}


# =========================================================
# Nested Path Utilities
# =========================================================

def parse_path(path):

    """
    Example:

    relationships.relationship[].type.text

    =>
    [
        ("relationships", False),
        ("relationship", True),
        ("type", False),
        ("text", False),
    ]
    """

    parts = []

    for part in path.split("."):

        if part.endswith("[]"):

            parts.append((part[:-2], True))

        else:

            parts.append((part, False))

    return parts


def get_nested_values(data, path):

    """
    Returns:

    [
        (parent, key, value)
    ]
    """

    parsed = parse_path(path)

    current = [(None, None, data)]

    for key, is_array in parsed:

        next_items = []

        for parent, parent_key, item in current:

            if not isinstance(item, dict):
                continue

            if key not in item:
                continue

            value = item[key]

            # ---------------------------------------------
            # Array
            # ---------------------------------------------

            if is_array:

                if isinstance(value, list):

                    for idx, array_item in enumerate(value):

                        next_items.append(
                            (value, idx, array_item)
                        )

            # ---------------------------------------------
            # Normal field
            # ---------------------------------------------

            else:

                next_items.append(
                    (item, key, value)
                )

        current = next_items

    return current


def set_nested_value(parent, key, value):

    if isinstance(parent, list):

        parent[key] = value

    elif isinstance(parent, dict):

        parent[key] = value


# =========================================================
# Engine
# =========================================================

class PreNormalizationEngine:

    def __init__(
        self,
        prenormalization_df: pd.DataFrame,
        source_config_df: pd.DataFrame,
    ):

        self.prenorm_df = prenormalization_df.fillna("")

        self.source_config_df = source_config_df.fillna("")

        self.source_entity_fields = (
            self._build_source_entity_field_map()
        )

        self.rules_by_source = {}

        for _, rule in self.prenorm_df.iterrows():

            self.rules_by_source.setdefault(
                rule["source"], []
            ).append(rule)

    # -----------------------------------------------------
    # Build source -> entity_field map
    # -----------------------------------------------------

    def _build_source_entity_field_map(self):

        result = {}

        for _, row in self.source_config_df.iterrows():

            dataset_code = str(row["source"]).strip()

            entity_field = str(
                row["entity_field"]
            ).strip()

            result[dataset_code] = entity_field

        return result
    
    # -----------------------------------------------------
    # Detect Entity Type
    # -----------------------------------------------------

    def detect_entity_type(self, dataset_code, raw_json):

        entity_field = self.source_entity_fields.get(dataset_code)

        if not entity_field:

            return None

        matches = get_nested_values(
            raw_json,
            entity_field,
        )

        if not matches:

            return None

        raw_entity_value = matches[0][2]

        rule_row = next(
            (
                rule
                for rule in self.rules_by_source.get(dataset_code, [])
                if rule["field"] == entity_field
                and rule["normalization_type"] == "enum"
            ),
            None,
        )

        if rule_row is None:

            return raw_entity_value

        handler = HANDLERS["enum"]

        normalized_entity = handler.normalize(
            raw_entity_value,
            rule_row["normalization_rule"],
        )

        return normalized_entity

    # -----------------------------------------------------
    # Normalize One Record
    # -----------------------------------------------------

    def pre_normalize_record(self, dataset_code, raw_json):

        normalized_json = deepcopy(raw_json)

        # ---------------------------------------------
        # Detect Entity Type
        # ---------------------------------------------

        entity_field = self.source_entity_fields.get(dataset_code)

        entity_type = self.detect_entity_type(
            dataset_code,
            normalized_json,
        )

        # ---------------------------------------------
        # Overwrite Entity Field
        # ---------------------------------------------

        if entity_field:

            matches = get_nested_values(
                normalized_json,
                entity_field,
            )

            for parent, key, _ in matches:

                set_nested_value(
                    parent,
                    key,
                    entity_type,
                )

        # ---------------------------------------------
        # Stamp the canonical entity_type
        # ---------------------------------------------
        # The mapper reads the resolved type from the single field
        # `entity_type`. Each list declares *where* its type lives via
        # sourceConfig (`entity_field`); once resolved here, we copy it into
        # `entity_type` so routing is general -- a new list needs only a
        # sourceConfig row + an enum rule, never a code change.

        if entity_type:

            normalized_json["entity_type"] = entity_type

        # ---------------------------------------------
        # Load Rules
        # ---------------------------------------------

        rules = [
            rule
            for rule in self.rules_by_source.get(dataset_code, [])
            if rule["entity_type"] in (entity_type, "*")
        ]

        # ---------------------------------------------
        # Apply Rules
        # ---------------------------------------------

        for rule in rules:

            field = str(rule["field"]).strip()

            normalization_type = str(
                rule["normalization_type"]
            ).strip()

            normalization_rule = str(
                rule["normalization_rule"]
            ).strip()

            # A blank target_field writes back to the matched path.
            # A separate top-level target preserves the source value.
            target_field = str(
                rule.get("target_field", "") or ""
            ).strip()

            if normalization_type == "enum_lookup" and (
                not target_field or target_field == field
            ):
                raise ValueError("enum_lookup requires a separate top-level target_field")

            # -----------------------------------------
            # Handler Exists?
            # -----------------------------------------

            if normalization_type not in HANDLERS:

                print(
                    f"[WARNING] "
                    f"Handler not found: "
                    f"{normalization_type}"
                )

                continue

            handler = HANDLERS[normalization_type]

            # -----------------------------------------
            # Find Matches
            # -----------------------------------------

            if field == "$":
                if not target_field:
                    raise ValueError("A whole-record rule requires target_field")
                matches = [(None, None, normalized_json)]
            else:
                matches = get_nested_values(
                    normalized_json,
                    field,
                )

            if not matches:

                continue

            # -----------------------------------------
            # Apply Normalization
            # -----------------------------------------

            for parent, key, original_value in matches:

                normalized_value = handler.normalize(
                    original_value,
                    normalization_rule,
                )

                if normalization_type == "designation_names" and isinstance(normalized_value, dict):
                    merge_match = re.fullmatch(
                        r"merge_aliases_from\s*=\s*(.+)", normalization_rule
                    )
                    if merge_match:
                        normalized_value = _merge_designation_aliases(
                            normalized_value,
                            normalized_json,
                            merge_match.group(1).strip(),
                        )

                if target_field:

                    normalized_json[target_field] = (
                        normalized_value
                    )

                else:

                    set_nested_value(
                        parent,
                        key,
                        normalized_value,
                    )

        return normalized_json

    # -----------------------------------------------------
    # Normalize JSONL
    # -----------------------------------------------------

    def normalize_jsonl(
        self,
        dataset_code,
        input_jsonl_path,
        output_jsonl_path,
    ):

        input_jsonl_path = Path(input_jsonl_path)

        output_jsonl_path = Path(output_jsonl_path)

        with open(
            input_jsonl_path,
            "r",
            encoding="utf-8",
        ) as infile, open(
            output_jsonl_path,
            "w",
            encoding="utf-8",
        ) as outfile:

            for line in infile:

                line = line.strip()

                if not line:
                    continue

                raw_json = json.loads(line)

                normalized_json = self.pre_normalize_record(
                    dataset_code,
                    raw_json,
                )

                outfile.write(
                    json.dumps(
                        normalized_json,
                        ensure_ascii=False,
                    )
                    + "\n"
                )



def run_pre_normalization(
    dataset_code,
    input_jsonl_path,
    output_jsonl_path,
    prenormalization_path,
    source_config_path,
):
    prenormalization_df = pd.read_excel(prenormalization_path)
    source_config_df = pd.read_excel(source_config_path)

    engine = PreNormalizationEngine(
        prenormalization_df,
        source_config_df,
    )

    engine.normalize_jsonl(
        dataset_code=dataset_code,
        input_jsonl_path=input_jsonl_path,
        output_jsonl_path=output_jsonl_path,
    )

    return output_jsonl_path
