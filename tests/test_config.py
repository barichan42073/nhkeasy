import pytest

from config import parse_arguments


@pytest.fixture
def config(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ANKI_LOCAL_DATA", str(tmp_path / "anki" / "collection.anki2"))
    monkeypatch.setattr("sys.argv", ["pipeline.py"])
    return parse_arguments()


def test_default_has_no_date_limit_but_caps_the_run(config):
    assert config.days_back is None
    assert config.cutoff_date is None
    assert config.max_articles == 12


@pytest.mark.parametrize(
    "args, days_back, max_articles",
    [
        (["--days-back", "5"], 5, None),
        (["--days-back", "0"], 0, None),
        (["--max-articles", "2"], None, 2),
        (["--reprocess"], 3, None),
        (["--reprocess", "--days-back", "9"], 9, None),
    ],
)
def test_explicit_selection_options(config, monkeypatch, args, days_back, max_articles):
    monkeypatch.setattr("sys.argv", ["pipeline.py", *args])
    parsed = parse_arguments()
    assert (parsed.days_back, parsed.max_articles) == (days_back, max_articles)
