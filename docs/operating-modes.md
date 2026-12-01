# Operating modes

| Mode | What runs | Needs | Can act externally? |
| --- | --- | --- | --- |
| Interactive | You ask, Claude drafts or researches with the tools in that conversation | Nothing | Only if you ask and the surface has the tool |
| Scheduled preparation | A scheduler runs approved research, imports, drafting, task updates | A scheduler you configure, the toolkit | No |
| Authorized execution | A connector sends, schedules, or updates within a saved scope | A connector, credentials, a saved grant | Yes, within limits |

The skill on its own is interactive. Nothing runs in the background unless you
set up a scheduler, and nothing should be described as running until you have
seen a run's output.

## Scheduled preparation

Use any scheduler (cron, launchd, Windows Task Scheduler, a hosted job). Example
cron entry that prepares the morning queue at 07:00 and never sends anything:

```cron
0 7 * * 1-5  cd /path/to/open-gtm && .venv/bin/open-gtm today --business maple-rye > ~/.open-gtm/today.json
```

Example research run, capped and resumable:

```cron
30 2 * * *  cd /path/to/open-gtm && .venv/bin/open-gtm research ingest --resume --max-sources 50 --max-requests 200 --max-runtime 900
```

## Daily monitoring scans

The monitoring scan (competitors, trends, people with a problem you solve) needs
Claude to read X and LinkedIn, so it runs as a Claude task, not a plain cron job:

- **Claude desktop app (recommended):** create a scheduled task, for example every
  day at 7:00, using the prompt in `skills/open-gtm/assets/scheduled-scan.md`.
  Scheduled tasks run on your computer, load skills from `~/.claude/skills`, and
  can use the browser where you are signed in to X and LinkedIn. You can also ask
  Claude: "Schedule my OpenGTM scan every day at 7am."
- **Claude Code in a terminal:** a cron or launchd job that runs Claude Code
  non-interactively with the same prompt. It can only use the tools that session
  has (usually web search, which lags for LinkedIn).
- **Cloud schedules** cannot use your signed-in browser, so they rely on web search.

Each run reads the watchlist, covers the time since the last scan, records what it
surfaced so the next run skips it, and delivers the digest. It never posts, replies,
likes, follows, or messages. Check the first scheduled run's digest before relying
on it.

## Authorized execution

1. Grant a scope in your own words (`open-gtm auth grant ...`). Draft-only is the
   default; research permission never implies send or spend permission.
2. Every action goes through `open-gtm action` / `execute_action`, which checks,
   in order: idempotency (no repeat of a completed or in-flight action), scope,
   expiry, revocation, spend cap and currency, daily volume in the business
   timezone, retry limit, dry-run, connector availability.
3. The action is marked in-flight before the connector is called. If the process
   dies mid-call, the next run reports `needs_review_in_flight` instead of sending
   again.
4. Every decision is appended to `audit.log.jsonl`. Review it with
   `open-gtm auth log`.
5. Pause everything at once with `open-gtm auth revoke`. Drafts and history stay.

Runs for one business never overlap (a lock file), and every run has a timeout,
request caps, and a dry-run option.
