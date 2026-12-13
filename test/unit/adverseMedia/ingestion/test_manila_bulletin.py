import json
from pathlib import Path
from unittest.mock import MagicMock, Mock
from xml.etree import ElementTree

from scrapy.http import XmlResponse

from ingestion.crawler.models import CrawlerTask
from ingestion.crawler.spiders.mediaSpider import MediaSpider
from ingestion.crawler.storage import CrawlerStorage
from repositories import jobStateRepository
from repositories.adverseMedia import mediaRepository
from scripts.adverseMedia._media_harness import get_media_config
from services.adverseMediaPipeline.mediaAcquisitionService import MediaAcquisitionService
from services.adverseMediaPipeline.mediaCoreService import MediaCoreService, connection_pool
from services.adverseMediaPipeline.mediaIdentityService import MediaIdentityService
from services.adverseMediaPipeline.mediaNormalizationService import MediaNormalizationService


DATASET = "MANILA_BULLETIN"


def feed(url, rows):
    root = ElementTree.Element("rss")
    channel = ElementTree.SubElement(root, "channel")
    for slug, title, body in rows:
        item = ElementTree.SubElement(channel, "item")
        ElementTree.SubElement(item, "link").text = f"https://mb.com.ph/article/{slug}"
        ElementTree.SubElement(item, "title").text = title
        ElementTree.SubElement(item, "description").text = body
        ElementTree.SubElement(item, "pubDate").text = "Wed, 09 Dec 2026 15:04:00 +0800"
    return XmlResponse(url=url, body=ElementTree.tostring(root), encoding="utf-8")


def test_initial_and_incremental_use_the_same_rss_discovery_route():
    _, source = get_media_config(DATASET)

    assert source["discovery"]["strategy"] == "rss"
    assert source["discovery"]["feed_urls"]
    assert "discovery_by_mode" not in source


def test_feed_replay_and_recovery(tmp_path, monkeypatch):
    global_config, source = get_media_config(DATASET)
    section_feed = source["discovery"]["feed_urls"][-1]
    monkeypatch.setattr(jobStateRepository, "STATE_DIR", tmp_path / "state")
    normalizer = MediaNormalizationService(global_config, source)
    known_keys = set()

    def spider():
        discovery = Mock()
        discovery.build_record_key.side_effect = lambda record: MediaIdentityService.generate_record_key(source, record)
        discovery.check_record_key.side_effect = lambda key: (key in known_keys, False)
        crawler = MediaSpider(
            task=CrawlerTask(url=source["url"], source_name=DATASET, list_name=DATASET),
            source_config=source,
            storage=CrawlerStorage(DATASET, DATASET, base_dir=str(tmp_path)),
            records=[],
            discovery_service=discovery,
        )
        crawler.pending_rss_feeds = 1
        return crawler

    rows = [
        ("101/world/an-article", "<b>First title</b>", "<p>First body.</p><p>Last paragraph.</p>"),
        ("102/world/another-article", "Second title", "<p>Second body.</p>"),
        ("101/world/alias", "Duplicate link", "<p>Duplicate article.</p>"),
        ("103/world/notitle", "", ""),
        ("104/world/unavailable", "Missing body", ""),
    ]
    first_spider = spider()
    interrupted = first_spider.parse_rss(feed(section_feed, rows))
    first = next(interrupted)
    interrupted.close()
    assert [r["extracted"]["SourceRecordId"] for r in first_spider.records] == ["101"]
    first_spider.discovery_service.mark_discovery_failure.assert_called_once_with(
        "INVALID_RSS_ARTICLE_CONTENT", prevent_known_stop=False,
    )

    recovered = MediaAcquisitionService._acquire_todo_items(source, source_id=1, dataset_id=2)
    assert recovered.completed_safely
    assert [r["extracted"]["SourceRecordId"] for r in recovered.records] == ["101", "102"]
    for article in recovered.records:
        saved = Path(article["detail_file_path"])
        assert saved.suffix == ".json"
        assert json.loads(saved.read_text(encoding="utf-8")) == article["extracted"]
    known_keys.update(r["record_key"] for r in recovered.records)

    first_payload = normalizer.normalize(first["extracted"])
    assert first_payload["Publisher"]["Name"] == "Manila Bulletin"
    assert first_payload["Metadata"]["Categories"] == ["World"]
    assert first_payload["Dates"][0]["FullDate"] == "2026-12-09"
    assert first_payload["Content"]["Title"] == "First title"
    assert first_payload["Content"]["BodyText"] == "First body.\n\nLast paragraph."
    assert first["extracted"]["BodyText"] == "<p>First body.</p><p>Last paragraph.</p>"

    replay = list(spider().parse_rss(feed(section_feed, rows)))
    assert len(replay) == 2
    assert replay[0]["is_known"] and replay[1]["is_known"]
    assert replay[0]["detail_file_path"] == first["detail_file_path"]
    assert replay[0]["extracted"] == first["extracted"]

    pool = MagicMock()
    monkeypatch.setattr(connection_pool, "getconn", pool.getconn)
    monkeypatch.setattr(connection_pool, "putconn", pool.putconn)
    current = Mock(return_value=None)
    insert = Mock(side_effect=lambda cursor, record_data: {"id": record_data["version_no"], **record_data})
    close = Mock()
    monkeypatch.setattr(mediaRepository, "find_current_media_record", current)
    monkeypatch.setattr(mediaRepository, "insert_media_record", insert)
    monkeypatch.setattr(mediaRepository, "close_current_media_record", close)
    monkeypatch.setattr(mediaRepository, "get_next_vv_media_id", Mock(return_value=123))
    monkeypatch.setattr(mediaRepository, "mark_media_file_parsed", Mock())

    def process(article, file_id):
        return MediaCoreService().process(
            media_payload=normalizer.normalize(article["extracted"]),
            record_key=article["record_key"],
            external_id=article["extracted"]["SourceRecordId"],
            media_file_id=file_id, source_id=1, dataset_id=2,
            record_type="Media", pipeline_version="test",
        )

    inserted = process(first, 1)
    assert (inserted["action"], inserted["version_no"]) == ("NEW", 1)
    current.return_value = {"id": 1, **inserted}
    assert process(replay[0], 1)["action"] == "SKIPPED"
    for file_id, body, expected in [
        (2, "<div>First body.</div><p>Last paragraph.</p>", ("UPDATED", 2)),
        (3, "<p>Edited body.</p><p>Last paragraph.</p>", ("UPDATED", 2)),
    ]:
        edited_rows = [(rows[0][0], rows[0][1], body), rows[1]]
        edited = list(spider().parse_rss(feed(section_feed, edited_rows)))[0]
        assert edited["record_key"] == first["record_key"]
        assert edited["detail_file_path"] != first["detail_file_path"]
        assert Path(first["detail_file_path"]).is_file()
        result = process(edited, file_id)
        assert (result["action"], result["version_no"]) == expected
        assert result["vv_media_id"] == inserted["vv_media_id"]
    assert insert.call_count == 3
    assert close.call_count == 2
    assert all(call.kwargs["core_record_id"] == 1 for call in close.call_args_list)
