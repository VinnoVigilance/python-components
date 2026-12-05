"""Regression coverage for GMA's in-article recommendations."""

from pathlib import Path

import pytest
import yaml
from scrapy.http import HtmlResponse

from ingestion.crawler.spiders.mediaSpider import MediaSpider


@pytest.mark.parametrize("with_related_stories", [True, False])
def test_gma_body_keeps_article_text_around_recommendations(with_related_stories):
    root = Path(__file__).resolve().parents[4]
    config = yaml.safe_load((root / "config/mediaSources.yaml").read_text(encoding="utf-8"))
    body_field = config["sources"]["GMA_NEWS"]["extraction"]["BodyText"]
    recommendations = """
        <div id="mrect_related_content_holder" class="offset-selected">
            <div id="story1_related_content" class="story_related_content_holder">
                <div class="stories">
                    <h2>Other Stories</h2>
                    <a href="/news/topstories/nation/123/another/story/">
                        <h3>Unrelated headline</h3>
                    </a>
                </div>
            </div>
        </div>
    """ if with_related_stories else ""
    response = HtmlResponse(
        url="https://www.gmanetwork.com/news/topstories/nation/456/article/story/",
        body=f"""
            <div class="story_main">
                <p>Opening <a href="/news/background/story/">background</a> paragraph.</p>
                {recommendations}
                <div><p>Closing paragraph.</p></div>
            </div>
        """.encode("utf-8"),
        encoding="utf-8",
    )
    spider = MediaSpider.__new__(MediaSpider)

    assert spider._extract_field(response, body_field) == (
        "Opening background paragraph. Closing paragraph."
    )
