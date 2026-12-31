# nhkeasy: Handoff Update (2026-12-31)

Follows `nhkeasy Article Page Handoff 2026-11-06.md`. Covers the missing-text
fix, history-based article selection (section 1a), the VM's scheduled runs, and
the repair of 27 blank pages.

## Start here next time

Everything below is pushed, and the VM is running it. **Still to watch:** the
first run after new articles appear, since the new version hasn't processed a
new article on the VM yet:

```bash
sudo journalctl -u deploy-nhk.service --since today --no-pager
```

## 1. What changed today (commit a5569b4)

- **Articles with no text yet are skipped.** nhkeasier sometimes publishes a
  story showing only the image and "Missing content". `article_fetch_runner.py`
  (`_has_article_body`) now skips these and doesn't save the page. An empty copy
  saved earlier is downloaded again.
- The default lookback also went from today-only to 3 days, but section 1a
  replaced that later the same day.

**Tested**

- 182 tests pass, including 10 new ones in `tests/test_article_fetch_runner.py`
  and `tests/test_config.py`.
- All 42 pages then saved on the laptop are still accepted as having text.
- One real laptop run (story 10233, no Kindle, audio or Anki) finished cleanly.
- **Not tested:** a real "Missing content" page; only made-up ones. The log line
  to look for is "has no article text yet".

## 1a. Later the same day: selection by history, not date

By default the pipeline now takes every article in the feed (about 3 weeks)
that isn't in `processed_history.json`, so a missed or failed article is retried
until it leaves the feed.

- **Start date:** the first run writes `feed/history_start.txt`, set to 3 days
  before that run. Older unprocessed articles are ignored for good.
- **Damaged history:** the run stops, before any LLM or feed call, if the history
  is unreadable, or missing while `history_start.txt` exists. To start over,
  delete both files (`delete_rss_files.sh` now does).
- **Limit:** 12 articles a run, oldest first. `--max-articles` changes it.
- **`--days-back N`** still works as a date limit, ignores the start date, and
  has no article limit unless `--max-articles` is given.
- **`--reprocess`** ignores the history and defaults to 3 days, newest first.

201 tests pass. Selection was also checked against the live feed; the VM
has since run it, but with no new articles to process.

## 2. First run on the VM: done

- Stories 10233-10236 (Dec 28) were already processed and published.
- `history_start.txt` was set to 2026-12-28T22:02:21 UTC.
- The default run kept all 50 feed articles and found nothing new.

## 3. Scheduled runs on the VM: confirmed

- **Timer:** `/etc/systemd/system/deploy-nhk.timer`, Mon-Fri at 11:30 and 15:30
  GMT. It starts `deploy-nhk.service`.
- **Script:** `/home/nev/deploy-nhk.sh` runs `git pull --ff-only`, then
  `pipeline.py` with no options, rsyncs to `/tmp/deploy_nhk`, then deploys:
  `npx wrangler pages deploy "$DEPLOY_DIR" --project-name=spring-math-7cbe --branch=main --commit-dirty=true`
- **Log:** `~/deploy-nhk.log` (steps only); pipeline output is in the journal.
- **Time limit:** raised from 10 to 40 minutes, because a 12-article run could
  take about 18. Set in
  `/etc/systemd/system/deploy-nhk.service.d/timeout.conf`.
- **Cloudflare only:** the timer doesn't update nhkeasy.mooo.com. That needs
  `./run_and_publish.sh`.
- A push to `main` goes live on the VM at the next scheduled run.

## 3a. Blank pages repaired

27 stories had been published with only a headline, because the pipeline ran
before nhkeasier posted the text: 10133-10135, 10149-10156, 10173-10176,
10185-10188, 10193-10196 and 10209-10212.

- **How:** a one-off feed file listing the pages containing "Missing content",
  run with `--feed-source /tmp/repair.rss --reprocess --days-back 60 --no-kindle
  --no-audio`. If the feed file is missing, the pipeline falls back to the
  existing `articles.json`, so don't run it without checking the file.
- **Checked:** all 27 have the full nhkeasier text and an English translation
  for every sentence, on both sites.
- **Not sent:** the corrected EPUBs are on the VM but did not go to Kindle, and
  their vocabulary did not go to Anki.
- 10133-10135 have no slowed audio.

## 4. Other open items

- **Gemini AFC** (automatic function calling): the log says it is enabled, but
  commit 2a6f75e (Nov 2) says it was turned off. No AFC setting was found in the
  top-level `.py` files. It caused no problem in today's run.
- **Not rechecked since November:** `--rebuild-html` on the VM, the VM's
  manifest dates and reading stats, story 10068's old page, and the furigana
  control on phones.
- **"Paragraph count mismatch" warning:** harmless. It appears when a paragraph
  holds more than one sentence; the code only logs it.
- **Slowed-audio player** (commits 42bab68 and d64e675, Nov 20) isn't described
  in any handoff note.
