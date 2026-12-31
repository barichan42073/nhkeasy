from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import pytest

from article_manager import filter_new_articles
from config import parse_arguments


@pytest.fixture
def config(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ANKI_LOCAL_DATA", str(tmp_path / "anki" / "collection.anki2"))
    monkeypatch.setattr("sys.argv", ["pipeline.py"])
    return parse_arguments()


def test_default_lookback_retries_skipped_articles_but_not_processed_ones(config):
    def article(name: str, days_old: float) -> dict:
        published = datetime.now(timezone.utc) - timedelta(days=days_old)
        return {"id": name, "link": name, "published": format_datetime(published)}

    articles = [
        article("skipped-two-days-ago", 2),
        article("already-processed", 2),
        article("too-old", 4),
    ]
    selected = filter_new_articles(
        articles, {"already-processed"}, config.cutoff_date
    )
    assert config.days_back == 3
    assert [a["id"] for a in selected] == ["skipped-two-days-ago"]
