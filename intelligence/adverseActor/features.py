"""Shared training/inference preprocessing; never consumes annotation evidence."""
import re

FEATURE_VERSION = "target-context-v1"


def contexts(article, entity):
    windows = []
    seen = []
    for mention in entity["mentions"]:
        field = mention["field"]
        if field not in ("title", "body"):
            raise ValueError("Invalid actor mention field")
        text = article[field]
        start, end = mention["start"], mention["end"]
        if (type(start) is not int or type(end) is not int or
                not 0 <= start < end <= len(text) or text[start:end] != mention["text"]):
            raise ValueError("Actor mention does not match source")
        if len(windows) == 3 or any(f == field and a <= start and end <= b for f, a, b in seen):
            continue
        lo, hi = max(0, start - 420), min(len(text), end + 520)
        seen.append((field, lo, hi))
        windows.append({"field": field, "start": lo, "end": hi, "text": text[lo:hi]})
    return windows


def features(row):
    if row["entityType"] not in ("INDIVIDUAL", "ORGANIZATION"):
        raise ValueError("Unsupported actor entity type")
    names = sorted({row["memberName"], *row.get("aliases", [])}, key=len, reverse=True)
    if not names or not all(isinstance(n, str) and n.strip() for n in names):
        raise ValueError("Actor names must be nonblank strings")
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(n) for n in names) + r")(?!\w)", re.I)
    clips, sides = [], []
    for context in row["contexts"]:
        text = context["text"]
        for match in list(pattern.finditer(text))[:2]:
            left = re.findall(r"\b\w+\b", text[max(0, match.start()-180):match.start()].lower())[-18:]
            right = re.findall(r"\b\w+\b", text[match.end():match.end()+180].lower())[:18]
            clips.append(pattern.sub(" TARGET ", text[max(0, match.start()-180):match.end()+180]))
            sides.extend("before_" + w for w in left)
            sides.extend("after_" + w for w in right)
    if not clips:
        raise ValueError("No target name found in actor contexts")
    return "entitytype_" + row["entityType"].lower() + "\n" + "\n".join(dict.fromkeys(clips)) + "\n" + " ".join(sides)
