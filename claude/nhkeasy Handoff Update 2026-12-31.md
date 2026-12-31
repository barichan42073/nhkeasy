# nhkeasy: Handoff Update (2026-12-31)

Follows `nhkeasy Article Page Handoff 2026-11-06.md`. Covers the missing-text
fix, history-based article selection (section 1a), and what to check about the VM's weekday script.

## Start here next time

1. **Laptop:** done. `a5569b4` and the history-based change (1a) are pushed.
2. **VM:** `git pull`, then check the history (section 2).
3. **VM:** find the Mon-Fri script and check it (section 3).

## 1. What changed today (commit a5569b4)

- **Articles with no text yet are skipped.** nhkeasier sometimes publishes a
  story showing only the image and "Missing content". `article_fetch_runner.py`
  (`_has_article_body`) now skips these and doesn't save the page. An empty copy
  saved earlier is downloaded again.
- **Default lookback is 3 days** (replaced later the same day, see 1a). `--days-back` in `config.py` was 0 (today,
  UTC), so an article skipped one day was too old to be retried the next.
  `--days-back 0` still means today only.
- **Limit:** if the text takes more than 3 days to appear, or nothing runs in
  that time, the article is missed unless a larger `--days-back` is used.
- `--reprocess` now covers 3 days by default as well.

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

201 tests pass. Selection was also checked against the live feed; no full
pipeline run was done with this change.

## 2. First run on the VM

The newest articles in the feed on 2026-12-31 were 10233-10236, published
Dec 28 at about 20:15 Japan time (11:15 UTC). Look for them in the VM's
`~/.local/share/nhkeasy/feed/processed_history.json`:

- **Listed:** nothing to catch up on.
- **Missing:** they are older than the start date a first run would set, so a
  default run skips them. Run `./run_and_publish.sh --days-back N`, with N large enough to
  reach Dec 28. Anything in that window that isn't in the history also goes to
  Kindle and Anki.

The laptop's history holds only story 10133, so a large `--days-back` there
could resend old articles to Kindle.

## 3. VM weekday automation: probably done, to confirm

The Nov 6 handoff listed this as the next task: a Mon-Fri systemd timer that
runs the pipeline and then deploys to Cloudflare Pages. The user says a daily
script already runs Mon-Fri on the VM. Its contents have not been seen, so it
isn't known whether it covers the deploy.

Find it on the VM:

```bash
crontab -l
systemctl list-timers --all
systemctl --user list-timers --all
```

Then check whether the script:

- [ ] passes `--days-back`. That turns off history-based
      selection; remove it.
- [ ] runs the `wrangler` deploy. If not, the public site is still updated by hand.
- [ ] runs `git pull`. If not, pull by hand after each push.

Record the script's path, schedule and exact wrangler command here (no tokens).

## 4. Other open items

- **Gemini AFC** (automatic function calling): the log says it is enabled, but
  commit 2a6f75e (Nov 2) says it was turned off. No AFC setting was found in the
  top-level `.py` files. It caused no problem in today's run.
- **Not rechecked since November:** `--rebuild-html` on the VM, the VM's
  manifest dates and reading stats, story 10068's old page, the paragraph and
  sentence count mismatch warning, and the furigana control on phones.
- **Slowed-audio player** (commits 42bab68 and d64e675, Nov 20) isn't described
  in any handoff note.
