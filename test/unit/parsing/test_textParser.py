import codecs

import pytest

from parsing.textParser import TextParser


pytestmark = pytest.mark.unit


def test_utf8_document_preserves_layout_and_original_bytes(tmp_path):
    text = "  Release No. 123\r\nRespondent: Café\n\nFile Number: 3-21943  \n"
    payload = text.encode("utf-8")
    path = tmp_path / "order.txt"
    path.write_bytes(payload)

    assert TextParser().parse(path) == [{"BodyText": text}]
    assert path.read_bytes() == payload


@pytest.mark.parametrize("marker,encoding", [
    (codecs.BOM_UTF8, "utf-8"),
    (codecs.BOM_UTF16_LE, "utf-16-le"),
    (codecs.BOM_UTF16_BE, "utf-16-be"),
    (codecs.BOM_UTF32_LE, "utf-32-le"),
    (codecs.BOM_UTF32_BE, "utf-32-be"),
])
def test_unicode_marker_overrides_configured_encoding(tmp_path, marker, encoding):
    text = "Order: Café — 東京\n"
    path = tmp_path / "order.txt"
    path.write_bytes(marker + text.encode(encoding))

    assert TextParser().parse(path, {"parser": {"encoding": "ascii"}}) == [{"BodyText": text}]


def test_explicit_legacy_encoding(tmp_path):
    path = tmp_path / "order.txt"
    path.write_bytes("Café €".encode("windows-1252"))

    assert TextParser().parse(path, {"parser": {"encoding": "windows-1252"}}) == [
        {"BodyText": "Café €"},
    ]


def test_invalid_utf8_fails_without_modifying_original(tmp_path):
    path = tmp_path / "order.txt"
    payload = b"Respondent: Caf\xe9"
    path.write_bytes(payload)

    with pytest.raises(ValueError, match="Plain-text decoding failed") as error:
        TextParser().parse(path)

    assert isinstance(error.value.__cause__, UnicodeDecodeError)
    assert path.read_bytes() == payload


@pytest.mark.parametrize("payload", [b"", b" \r\n\t"])
@pytest.mark.parametrize("required", [False, True])
def test_empty_document_respects_require_text_and_keeps_original(tmp_path, payload, required):
    path = tmp_path / "order.txt"
    path.write_bytes(payload)
    config = {"parser": {"require_text": required}}

    if required:
        with pytest.raises(ValueError, match="returned no text"):
            TextParser().parse(path, config)
    else:
        assert TextParser().parse(path, config) == [{"BodyText": None}]

    assert path.read_bytes() == payload


def test_missing_file_remains_a_file_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        TextParser().parse(tmp_path / "missing.txt")
