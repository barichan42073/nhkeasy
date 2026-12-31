"""
Module for fetching and staging raw article HTML content, and extracting
the plain-text payload used for Gemini analysis.
"""

import logging
import re

import nhkeasier_to_epub
from config import PipelineConfig
from utils import sanitize_filename

logger = logging.getLogger(__name__)


_JAPANESE_CHARS = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
MIN_BODY_JAPANESE_CHARS = 40


def _has_article_body(raw_html: str) -> bool:
    """False when nhkeasier has published the story without its text yet:
    the page shows only the image and 'Missing content'."""
    from bs4 import BeautifulSoup

    article = BeautifulSoup(raw_html, "html.parser").find("article", lang="ja")
    if article is None:
        return True  # not an nhkeasier page; let the normal extractor decide
    for tag in article.find_all(["h1", "h2", "h3", "h4", "time", "rt", "rp"]):
        tag.decompose()
    text = article.get_text(" ", strip=True)
    if "Missing content" in text:
        return False
    return len(_JAPANESE_CHARS.findall(text)) >= MIN_BODY_JAPANESE_CHARS


async def fetch_and_stage_article_html(
    article: dict, config: PipelineConfig
) -> tuple[str, str]:
    """
    Fetches the raw HTML for an article (reusing a staged copy on disk if one
    already exists), then extracts the plain-text content used as the payload
    for Gemini analysis.

    Returns a tuple of (raw_html_content, article_text_for_gemini). On any
    failure, returns ("", "") so callers can skip the article.
    """
    article_link = article["link"]
    article_title = article.get("title", "Untitled Article")
    article_id = article.get("id", article_link)

    html_filename = (
        f"{sanitize_filename(article_title)}_{sanitize_filename(article_id)}.html"
    )
    staged_html_path = config.staging_dir / html_filename

    if staged_html_path.exists() and _has_article_body(
        staged_html_path.read_text(encoding="utf-8")
    ):
        logger.info(
            "Using staged HTML for '%s' from '%s'.", article_title, staged_html_path
        )
        raw_html_content = staged_html_path.read_text(encoding="utf-8")
    else:
        logger.info("Fetching HTML for '%s' from '%s'.", article_title, article_link)
        try:
            raw_html_content = await nhkeasier_to_epub.fetch_article_html(
                article_link
            )
        except Exception:
            logger.exception(
                "Failed to fetch HTML for article '%s' (%s).",
                article_title,
                article_link,
            )
            return "", ""

        if not _has_article_body(raw_html_content):
            logger.warning(
                "'%s' has no article text yet (nhkeasier shows 'Missing content'); "
                "skipping it so a later run picks it up.",
                article_title,
            )
            return "", ""

        try:
            staged_html_path.write_text(raw_html_content, encoding="utf-8")
            logger.debug(
                "Staged HTML for '%s' saved to '%s'.", article_title, staged_html_path
            )
        except OSError:
            logger.exception(
                "Failed to stage HTML for '%s' to '%s'.",
                article_title,
                staged_html_path,
            )

    try:
        _title, article_text_for_gemini, _image_url = (
            nhkeasier_to_epub.extract_article_content_from_html(
                raw_html_content, base_url=article_link
            )
        )
    except Exception:
        logger.exception(
            "Failed to extract content from article '%s' (%s).",
            article_title,
            article_link,
        )
        return "", ""

    return raw_html_content, article_text_for_gemini
