"""Parse one plain-text document into one record without changing its layout."""

import codecs
from pathlib import Path


class TextParser:
    """Return BodyText using BOM detection or an explicit character encoding.

    Settings live under ``parser``: ``encoding`` defaults to UTF-8 and
    ``require_text`` defaults to false. A Unicode byte-order mark takes
    precedence over encoding. Legacy encodings must be configured explicitly;
    decoding errors are never ignored or replaced. Response charset selection
    belongs to acquisition, which can pass the selected encoding here.

    This parser does not download files, detect HTML error responses, invoke
    OCR, split publications into lines, or modify the stored original bytes.
    """

    def parse(self, file_path, config=None):
        settings = (config or {}).get("parser") or {}
        payload = Path(file_path).read_bytes()
        encoding = settings.get("encoding", "utf-8")

        if payload.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
            encoding = "utf-32"
        elif payload.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            encoding = "utf-16"
        elif payload.startswith(codecs.BOM_UTF8):
            encoding = "utf-8-sig"

        try:
            text = payload.decode(encoding, errors="strict")
        except UnicodeDecodeError as error:
            raise ValueError(
                f"Plain-text decoding failed with encoding {encoding!r}; "
                "configure the document's encoding explicitly. Original file is retained."
            ) from error

        if settings.get("require_text", False) and not text.strip():
            raise ValueError(
                "Plain-text document returned no text; original file is retained."
            )

        return [{"BodyText": text if text.strip() else None}]
