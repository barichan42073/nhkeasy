import asyncio
from types import SimpleNamespace

import pytest

import article_fetch_runner as afr

BODY = "これは記事の本文です。日本でたくさんの雨が降りました。" * 3
ARTICLE = {
    "id": "https://nhkeasier.com/story/1/",
    "link": "https://nhkeasier.com/story/1/",
    "title": "雨",
}


def page(body: str) -> str:
    return (
        '<html><body><article lang="ja"><h3>とても長い記事のタイトルです</h3>'
        f"<time>2026年12月31日</time>{body}</article></body></html>"
    )


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Runs the fetch step with a fake download; returns (result, fetch count)."""

    def _run(fetched_html: str, staged_html: str | None = None):
        calls = []

        async def fake_fetch(link):
            calls.append(link)
            return fetched_html

        monkeypatch.setattr(afr.nhkeasier_to_epub, "fetch_article_html", fake_fetch)
        monkeypatch.setattr(
            afr.nhkeasier_to_epub,
            "extract_article_content_from_html",
            lambda html, base_url: ("雨", "text", None),
        )
        name = (
            f"{afr.sanitize_filename(ARTICLE['title'])}_"
            f"{afr.sanitize_filename(ARTICLE['id'])}.html"
        )
        if staged_html is not None:
            (tmp_path / name).write_text(staged_html, encoding="utf-8")
        result = asyncio.run(
            afr.fetch_and_stage_article_html(
                ARTICLE, SimpleNamespace(staging_dir=tmp_path)
            )
        )
        return result, len(calls), tmp_path / name

    return _run


@pytest.mark.parametrize(
    "html, expected",
    [
        (page(f"<p>{BODY}</p>"), True),
        (page("<p>Missing content</p>"), False),
        (page(f"<p>Missing content</p><p>{BODY}</p>"), False),
        (page("<img src='x.jpg'>"), False),
        (page("<ruby>雨<rt>" + "あめ" * 40 + "</rt></ruby>"), False),
        ("<html><body><p>other site</p></body></html>", True),
    ],
)
def test_has_article_body(html, expected):
    assert afr._has_article_body(html) is expected


def test_page_without_text_is_skipped_and_not_staged(run):
    result, _, staged = run(page("<p>Missing content</p>"))
    assert result == ("", "")
    assert not staged.exists()


def test_staged_page_without_text_is_fetched_again(run):
    good = page(f"<p>{BODY}</p>")
    result, fetches, staged = run(good, staged_html=page("<p>Missing content</p>"))
    assert result == (good, "text")
    assert fetches == 1
    assert staged.read_text(encoding="utf-8") == good


def test_staged_page_with_text_is_reused(run):
    good = page(f"<p>{BODY}</p>")
    result, fetches, _ = run("unused", staged_html=good)
    assert result == (good, "text")
    assert fetches == 0
