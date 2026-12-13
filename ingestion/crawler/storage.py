import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional


class CrawlerStorage:
    def __init__(
        self,
        source_name: str,
        list_name: str,
        base_dir: str = "data/downloads",
        detail_directory: Optional[str] = "attachments/members",
    ):
        now = datetime.now()

        self.source_name = source_name
        self.list_name = list_name

        self.base_path = (
            Path(base_dir)
            / source_name
            / list_name
            / f"year={now.year}"
            / f"month={now.month:02d}"
            / f"day={now.day:02d}"
        )

        self.base_path.mkdir(
            parents=True,
            exist_ok=True,
        )

        # Existing Watchlist behavior:
        #
        # detail_directory = "attachments/members"
        #
        # Media:
        #
        # detail_directory = None
        #
        # which means save detail HTML files
        # directly inside the date folder.
        if detail_directory:
            self.detail_path = (
                self.base_path
                / detail_directory
            )
        else:
            self.detail_path = self.base_path

        self.detail_path.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.source_file_path = (
            self.base_path
            / f"{list_name}_{now:%Y%m%d_%H%M%S}.html"
        )

    def save_source_html(
        self,
        content: str,
    ) -> str:
        self.source_file_path.write_text(
            content,
            encoding="utf-8",
        )

        return str(
            self.source_file_path
        )

    def save_detail_html(
        self,
        record_id: str,
        content: str,
    ) -> str:
        file_path = (
            self.detail_path
            / f"{record_id}.html"
        )

        file_path.write_text(
            content,
            encoding="utf-8",
        )

        return str(file_path)

    def save_listing_html(self, url: str, content: str) -> str:
        """Retain every listing URL independently, without overwriting the source file."""
        directory = self.base_path / "listings" / self.source_file_path.stem
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{hashlib.sha256(url.encode('utf-8')).hexdigest()}.html"
        temporary = path.with_suffix(".html.tmp")
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(path)
        return str(path.resolve())

    def save_detail_file(self, record_id: str, content: bytes, extension: str) -> str:
        """Save a binary publication atomically in the existing detail directory."""
        if not record_id.isalnum() or not extension.isalnum():
            raise ValueError("Binary filename and extension must be alphanumeric")
        path = self.detail_path / f"{record_id}.{extension}"
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_bytes(content)
        temporary.replace(path)
        return str(path.resolve())
