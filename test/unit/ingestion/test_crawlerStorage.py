"""File integrity checks for crawler publication storage."""

from pathlib import Path

import pytest

from ingestion.crawler.storage import CrawlerStorage


pytestmark = pytest.mark.unit


def test_binary_storage_preserves_bytes_and_replaces_existing_destination(tmp_path):
    storage = CrawlerStorage(dataset_code="TEST_DATASET", base_dir=str(tmp_path), detail_directory="")
    payload = b"%PDF-1.7\n\x00\xff\x80\n"

    path = Path(storage.save_detail_file("abc123", payload, "pdf"))

    assert path.is_absolute()
    assert path.parent == storage.detail_path.resolve()
    assert path.read_bytes() == payload
    assert not path.with_suffix(".pdf.tmp").exists()

    storage.save_detail_file("abc123", b"%PDF-replacement", "pdf")
    assert path.read_bytes() == b"%PDF-replacement"


@pytest.mark.parametrize("record_id,extension", [
    ("../outside", "pdf"), ("abc", "../pdf"), ("", "pdf"), ("abc", ""),
])
def test_invalid_filename_components_write_nothing(tmp_path, record_id, extension):
    storage = CrawlerStorage(dataset_code="TEST_DATASET", base_dir=str(tmp_path))

    with pytest.raises(ValueError):
        storage.save_detail_file(record_id, b"content", extension)

    assert not list(storage.detail_path.iterdir())


def test_interrupted_write_preserves_existing_publication(tmp_path, monkeypatch):
    storage = CrawlerStorage(dataset_code="TEST_DATASET", base_dir=str(tmp_path))
    path = Path(storage.save_detail_file("abc123", b"original", "pdf"))

    def interrupted_write(temporary, content):
        with temporary.open("wb") as handle:
            handle.write(content[:2])
        raise OSError("interrupted write")

    monkeypatch.setattr(Path, "write_bytes", interrupted_write)

    with pytest.raises(OSError, match="interrupted write"):
        storage.save_detail_file("abc123", b"replacement", "pdf")

    assert path.read_bytes() == b"original"


def test_existing_html_storage_preserves_unicode(tmp_path):
    storage = CrawlerStorage(dataset_code="TEST_DATASET", base_dir=str(tmp_path))
    html = "<p>Philippines \u00f1</p>"

    path = Path(storage.save_detail_html("html1", html))

    assert path.read_text(encoding="utf-8") == html


def test_listing_pages_remain_separate_from_each_other_and_publication_html(tmp_path):
    storage = CrawlerStorage(dataset_code="TEST_DATASET", base_dir=str(tmp_path), detail_directory="")
    source = Path(storage.save_source_html("source original"))
    row = Path(storage.save_detail_html("row1", "row original"))
    first = Path(storage.save_listing_html("https://example.test/news", "<main>Page one ñ</main>"))
    second = Path(storage.save_listing_html("https://example.test/news?page=1", "<main>Page two</main>"))

    assert first.is_absolute() and second.is_absolute()
    assert first != second
    assert first.parent == second.parent == storage.base_path / "listings" / storage.source_file_path.stem
    assert first.read_text(encoding="utf-8") == "<main>Page one ñ</main>"
    assert second.read_text(encoding="utf-8") == "<main>Page two</main>"
    assert source.read_text(encoding="utf-8") == "source original"
    assert row.read_text(encoding="utf-8") == "row original"
    assert not list(first.parent.glob("*.tmp"))

    replacement = storage.save_listing_html("https://example.test/news", "updated page one")
    assert Path(replacement) == first
    assert first.read_text(encoding="utf-8") == "updated page one"
    assert second.read_text(encoding="utf-8") == "<main>Page two</main>"


def test_failed_listing_replacement_preserves_saved_page(tmp_path, monkeypatch):
    storage = CrawlerStorage(dataset_code="TEST_DATASET", base_dir=str(tmp_path))
    url = "https://example.test/news?page=1"
    path = Path(storage.save_listing_html(url, "original page"))

    def fail_replace(temporary, destination):
        raise OSError("replacement failed")

    monkeypatch.setattr(Path, "replace", fail_replace)

    with pytest.raises(OSError, match="replacement failed"):
        storage.save_listing_html(url, "new page")

    assert path.read_text(encoding="utf-8") == "original page"
