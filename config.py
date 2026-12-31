"""
Configuration module for the NHK Easy News pipeline.

This module defines a dataclass for pipeline configuration parameters
and a function to parse command-line arguments.
"""

import argparse
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

import llm

# Load .env once, at import time and BEFORE PipelineConfig is defined, because
# the dataclass defaults below (KINDLE_EMAIL, COMBINED_MP3_EMAIL) read the
# environment when the class is created. Real environment variables win over
# .env values (no override=True).
load_dotenv()


# --reprocess ignores the history, so it needs a date limit of its own.
REPROCESS_DAYS_BACK = 3

# Most articles handled per run when no date limit is given (about three days'
# worth). The rest are left for later runs.
DEFAULT_MAX_ARTICLES = 12


@dataclass
class PipelineConfig:
    """
    Configuration parameters for the NHK Easy News processing pipeline.
    """

    nhkeasy_dir: Path
    feed_dir: Path
    articles_json: Path
    processed_history_json: Path
    history_start_file: Path
    unique_vocab_json: Path
    staging_dir: Path
    epubs_dir: Path
    audio_dir: Path
    slow_audio_dir: Path
    combined_audio_path: Path
    vocab_dir: Path
    anki_local_db_path: Path
    days_back: int | None  # None: rely on the processed history
    # Provider-qualified spec, or a comma-separated fallback chain, e.g.
    # "gemini/gemini-3.8-flash,deepseek/deepseek-flash"
    model_name: str
    keep_md: bool
    max_articles: int | None
    no_audio: bool
    keep_slow_mp3: bool
    only_slowrecord: bool
    no_anki: bool
    anki_output_dir: Path
    send_anki_to_app: bool
    no_kindle: bool
    generate_html: bool = True
    html_output_dir: Path = Path("html_output")
    smartreader_dir: Path = Path("smartreader")
    use_staged_analysis: bool = False
    verbose: bool = False
    kindle_email: str = os.getenv("KINDLE_EMAIL", "")
    combined_mp3_email: str = os.getenv("COMBINED_MP3_EMAIL", "")
    feed_source: str | None = None
    api_key_env: str | None = None  # env var holding the LLM API key
    reprocess: bool = False  # ignore processed history and leave it unchanged
    rebuild_html: bool = False  # only rebuild all article pages and the index

    @property
    def cutoff_date(self) -> datetime | None:
        """The cutoff set by --days-back, or None when selection relies on the
        processed history."""
        if self.days_back is None:
            return None
        if self.days_back == 0:
            today = datetime.now(timezone.utc).date()
            return datetime(today.year, today.month, today.day, tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - timedelta(days=self.days_back)

    @property
    def send_to_kindle(self) -> bool:
        """Helper property for Kindle sending status."""
        return not self.no_kindle

    @property
    def index_html_path(self) -> Path:
        """Path to the generated index.html file in the top-level nhkeasy directory."""
        return self.nhkeasy_dir / "index.html"

    def __post_init__(self):
        """Ensure all necessary directories exist after initialization."""
        self.nhkeasy_dir.mkdir(parents=True, exist_ok=True)
        self.feed_dir.mkdir(parents=True, exist_ok=True)
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        self.epubs_dir.mkdir(parents=True, exist_ok=True)
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self.slow_audio_dir.mkdir(parents=True, exist_ok=True)
        self.vocab_dir.mkdir(parents=True, exist_ok=True)
        self.anki_local_db_path.parent.mkdir(parents=True, exist_ok=True)
        self.html_output_dir.mkdir(parents=True, exist_ok=True)
        self.smartreader_dir.mkdir(parents=True, exist_ok=True)


def parse_arguments() -> PipelineConfig:
    """Parses command-line arguments and returns a PipelineConfig object."""
    parser = argparse.ArgumentParser(
        description="Process new NHK Easy articles from RSS feed into EPUBs."
    )
    parser.add_argument(
        "--days-back",
        type=int,
        default=None,
        help="Only consider articles from this many days back; 0 means today "
        "(UTC). By default there is no date limit: every article still in the "
        "feed that isn't in the processed history is eligible, from the date "
        "of the first history-based run onwards. With --reprocess the default "
        f"is {REPROCESS_DAYS_BACK}.",
    )
    parser.add_argument(
        "--feed-source",
        type=str,
        default=None,
        help="Path to a local RSS file or a custom feed URL.",
    )
    parser.add_argument(
        "--model",
        default=",".join(llm.DEFAULT_FALLBACK_CHAIN),
        dest="model_name",
        help="LLM to use as <provider>/<model> (providers: gemini, deepseek, "
        "groq), or a comma-separated chain tried in order if one fails, e.g. "
        "gemini/gemini-3.8-flash,deepseek/deepseek-flash. Models whose API key "
        "is missing are skipped with a warning "
        f"(default: {','.join(llm.DEFAULT_FALLBACK_CHAIN)}).",
    )
    parser.add_argument(
        "--api-key-env",
        default=None,
        help="Name of the environment variable (e.g. from .env) holding the API "
        "key. Defaults to the provider's usual variable, such as GEMINI_API_KEY "
        "or DEEPSEEK_API_KEY. Only valid with a single --model, not a chain.",
    )
    parser.add_argument(
        "--keep-md",
        action="store_true",
        help="Keep the intermediate .md and .txt files beside each EPUB.",
    )
    parser.add_argument(
        "--max-articles",
        type=int,
        default=None,
        help="Maximum number of eligible articles to process, oldest first "
        "(newest first with --reprocess). Default: "
        f"{DEFAULT_MAX_ARTICLES}, or no limit with --days-back or --reprocess.",
    )
    parser.add_argument(
        "--no-audio",
        action="store_true",
        help="Skip all audio: no slowed MP3s, no combined MP3, no audio email.",
    )
    parser.add_argument(
        "--keep-slow-mp3",
        action="store_true",
        help="No longer needed: per-article slowed MP3s are always kept (the site links to them).",
    )
    parser.add_argument(
        "--only-slowrecord",
        action="store_true",
        help="Only generate slowed-down audio MP3s.",
    )
    parser.add_argument(
        "--no-anki",
        action="store_true",
        help="Skip Anki package generation.",
    )
    parser.add_argument(
        "--anki-output-dir",
        type=Path,
        default=None,
        help="Directory to save Anki packages.",
    )
    parser.add_argument(
        "--no-anki-import",
        action="store_false",
        dest="send_anki_to_app",
        default=True,
        help="Do not automatically import generated Anki packages.",
    )
    parser.add_argument(
        "--no-kindle",
        action="store_true",
        help="Do not send generated EPUBs to Kindle.",
    )
    parser.add_argument(
        "--generate-html",
        type=lambda x: x.lower() == "true",
        nargs="?",
        const=True,
        default=True,
        help="Generate interactive HTML pages.",
    )
    parser.add_argument(
        "--use-staged-analysis",
        action="store_true",
        help="Use existing staged analysis JSON files if available.",
    )
    parser.add_argument(
        "--reprocess",
        action="store_true",
        help="Process eligible articles even if they are already in the "
        "processed history, and do not record them in it. Lets you rerun the "
        "same article repeatedly (e.g. while tuning EPUB formatting) without "
        "editing processed_history.json. Implies --no-anki.",
    )
    parser.add_argument(
        "--rebuild-html",
        action="store_true",
        help="Only rebuild every article page in the manifest, plus the index "
        "and archive, from the saved staging HTML and analysis JSON, using the "
        "current templates. No feed fetch, LLM calls, EPUB, audio or Anki.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose (DEBUG) logging.",
    )
    args = parser.parse_args()

    if args.days_back is None:
        if args.reprocess:
            args.days_back = REPROCESS_DAYS_BACK
        elif args.max_articles is None:
            args.max_articles = DEFAULT_MAX_ARTICLES

    nhkeasy_dir = Path.home() / ".local" / "share" / "nhkeasy"
    feed_dir = nhkeasy_dir / "feed"
    epubs_dir = nhkeasy_dir / "epubs"

    if args.anki_output_dir is None:
        args.anki_output_dir = epubs_dir

    return PipelineConfig(
        nhkeasy_dir=nhkeasy_dir,
        feed_dir=feed_dir,
        articles_json=feed_dir / "articles.json",
        processed_history_json=feed_dir / "processed_history.json",
        history_start_file=feed_dir / "history_start.txt",
        unique_vocab_json=nhkeasy_dir / "vocabulary" / "unique_vocab.json",
        staging_dir=nhkeasy_dir / "staging",
        epubs_dir=epubs_dir,
        audio_dir=nhkeasy_dir / "audio",
        slow_audio_dir=nhkeasy_dir / "slow_audio",
        combined_audio_path=nhkeasy_dir / "combined_slowed.mp3",
        vocab_dir=nhkeasy_dir / "vocabulary",
        anki_local_db_path=Path(
            os.getenv(
                "ANKI_LOCAL_DATA",
                "/home/nev/pyprojects/data/local_anki_data/collection.anki2",
            )
        ),
        days_back=args.days_back,
        model_name=args.model_name,
        keep_md=args.keep_md,
        max_articles=args.max_articles,
        no_audio=args.no_audio,
        keep_slow_mp3=args.keep_slow_mp3,
        only_slowrecord=args.only_slowrecord,
        no_anki=args.no_anki or args.reprocess,  # --reprocess implies --no-anki
        anki_output_dir=args.anki_output_dir,
        send_anki_to_app=args.send_anki_to_app,
        no_kindle=args.no_kindle,
        generate_html=args.generate_html,
        html_output_dir=nhkeasy_dir / "html_output",
        smartreader_dir=nhkeasy_dir / "smartreader",
        use_staged_analysis=args.use_staged_analysis,
        verbose=args.verbose,
        feed_source=args.feed_source,
        api_key_env=args.api_key_env,
        reprocess=args.reprocess,
        rebuild_html=args.rebuild_html,
    )
