"""Tests for choosing articles from the processed history instead of a date."""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from types import SimpleNamespace
from unittest.mock import patch

import pytest

import article_manager
import fetch_rss
import pipeline
from article_manager import HistoryError


def _article(name, days_old):
    published = datetime.now(timezone.utc) - timedelta(days=days_old)
    return {"id": name, "link": name, "published": format_datetime(published)}


def _config(tmp_path, **kw):
    base = dict(
        articles_json=tmp_path / "articles.json",
        processed_history_json=tmp_path / "processed_history.json",
        history_start_file=tmp_path / "history_start.txt",
        cutoff_date=None,
        max_articles=12,
        reprocess=False,
    )
    base.update(kw)
    return SimpleNamespace(**base)


def _set_start(config, days_ago):
    start = datetime.now(timezone.utc) - timedelta(days=days_ago)
    config.history_start_file.write_text(start.isoformat(), encoding="utf-8")


def _select(config, articles):
    config.articles_json.write_text(json.dumps(articles), encoding="utf-8")
    history, cutoff = pipeline._load_selection_state(config)
    selected, _ids = pipeline._load_and_filter_articles(config, history, cutoff)
    return [a["id"] for a in selected]


def test_first_run_ignores_the_old_feed_and_records_the_start(tmp_path):
    config = _config(tmp_path)
    assert _select(config, [_article("new", 1), _article("old", 10)]) == ["new"]
    assert json.loads(config.processed_history_json.read_text()) == []
    first_start = config.history_start_file.read_text()

    _select(config, [])
    assert config.history_start_file.read_text() == first_start


def test_first_run_keeps_an_existing_history(tmp_path):
    config = _config(tmp_path)
    config.processed_history_json.write_text('["done"]')
    assert _select(config, [_article("new", 1), _article("done", 1)]) == ["new"]
    assert json.loads(config.processed_history_json.read_text()) == ["done"]


def test_unprocessed_article_stays_eligible_however_old(tmp_path):
    config = _config(tmp_path)
    config.processed_history_json.write_text('["done"]')
    _set_start(config, 30)
    articles = [_article("done", 5), _article("missed", 18), _article("ancient", 40)]
    assert _select(config, articles) == ["missed"]


def test_limit_takes_the_oldest_in_feed_order(tmp_path):
    config = _config(tmp_path, max_articles=2)
    config.processed_history_json.write_text("[]")
    _set_start(config, 30)
    articles = [_article("a", 1), _article("b", 2), _article("c", 3)]
    assert _select(config, articles) == ["b", "c"]


def test_days_back_overrides_the_start_date(tmp_path):
    cutoff = datetime.now(timezone.utc) - timedelta(days=10)
    config = _config(tmp_path, cutoff_date=cutoff, max_articles=None)
    assert _select(config, [_article("a", 1), _article("b", 8)]) == ["a", "b"]


def test_reprocess_needs_no_history_and_takes_the_newest(tmp_path):
    cutoff = datetime.now(timezone.utc) - timedelta(days=3)
    config = _config(tmp_path, reprocess=True, cutoff_date=cutoff, max_articles=1)
    config.processed_history_json.write_text("{broken")
    assert _select(config, [_article("a", 1), _article("b", 2)]) == ["a"]
    assert not config.history_start_file.exists()


@pytest.mark.parametrize("content", ["", "[\"a\"", "{}", "[1]"])
def test_damaged_history_stops(tmp_path, content):
    config = _config(tmp_path)
    config.processed_history_json.write_text(content)
    with pytest.raises(HistoryError):
        pipeline._load_selection_state(config)
    assert config.processed_history_json.read_text() == content


def test_history_missing_after_first_run_stops(tmp_path):
    config = _config(tmp_path)
    _set_start(config, 5)
    with pytest.raises(HistoryError, match="missing"):
        pipeline._load_selection_state(config)


def test_unreadable_start_date_stops(tmp_path):
    config = _config(tmp_path)
    config.processed_history_json.write_text("[]")
    config.history_start_file.write_text("nonsense")
    with pytest.raises(HistoryError):
        pipeline._load_selection_state(config)


def test_main_exits_before_llm_or_feed_when_history_is_damaged(tmp_path):
    config = _config(tmp_path, verbose=False, rebuild_html=False)
    config.processed_history_json.write_text("{broken")
    with patch.object(pipeline, "parse_arguments", return_value=config), \
         patch.object(pipeline.llm, "make_fallback_client") as make_client, \
         patch.object(pipeline.fetch_rss, "save_feed_data") as fetch:
        with pytest.raises(SystemExit) as stopped:
            asyncio.run(pipeline.main())
    assert stopped.value.code == 1
    make_client.assert_not_called()
    fetch.assert_not_called()


def test_feed_keeps_old_entries_only_without_a_date_limit(tmp_path):
    published = format_datetime(datetime.now(timezone.utc) - timedelta(days=15))
    rss = tmp_path / "feed.rss"
    rss.write_text(
        "<rss version='2.0'><channel><title>t</title><item><title>Old</title>"
        "<link>https://example.com/1</link><description>x</description>"
        f"<pubDate>{published}</pubDate></item></channel></rss>"
    )
    out = tmp_path / "articles.json"
    fetch_rss.save_feed_data(feed_source=rss, output_file=out)
    assert len(json.loads(out.read_text())) == 1
    fetch_rss.save_feed_data(days_back=3, feed_source=rss, output_file=out)
    assert json.loads(out.read_text()) == []
