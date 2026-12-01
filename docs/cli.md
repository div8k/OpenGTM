# Toolkit command reference

All machine-readable output is JSON and includes `schema_version`. Add `--csv`
where noted. `--business <id>` can be left out when exactly one business exists.
Everything below is fictional example data.

## Business memory

```bash
open-gtm init-business maple-rye --name "Maple & Rye (fictional)" --timezone America/Toronto --currency CAD
open-gtm business set --key best_sellers --value '["sourdough","butter tarts"]' --source user
open-gtm business set --key segment --value "office workers" --source inference --ref "weekday lunch sales"
open-gtm business set --key monthly_revenue --unknown          # unknown, never 0
open-gtm business show
open-gtm business export --out maple-rye.json
open-gtm business currency --value USD --rate 0.72 --rate-date 2026-11-17
open-gtm business timezone --value America/Vancouver
open-gtm business delete --yes                                  # permanent
```

## Creators

```bash
open-gtm creators import candidates.csv        # format: skills/open-gtm/assets/creator-shortlist.md
open-gtm creators rank --campaign campaign.json
open-gtm creators rank --campaign campaign.json --csv > ranked.csv
open-gtm creator-state move creator-a --to screened --evidence "opened 10 recent posts"
open-gtm creator-state move creator-a --to contacted --evidence "sent via Instagram DM" --evidence-kind user_confirmed
```

`campaign.json`:

```json
{
  "id": "saturday-box",
  "objective": "hybrid",
  "requires_on_site": true,
  "filming_locations": ["Brampton"],
  "target_audience_geos": ["Brampton", "Mississauga"],
  "budget_per_creator": 150,
  "currency": "CAD",
  "needs_paid_usage": false,
  "deadline": "2026-12-15",
  "views_reference": 2000
}
```

`objective` is `asset_production`, `audience_distribution`, or `hybrid`. Optional
`weights` override the defaults per objective (each set must total 100).

A move to `contacted` needs `--evidence-kind` of `sent_message`,
`connector_receipt`, or `user_confirmed`; a draft never counts.

## Prospects

```bash
open-gtm prospects add acme --name "Acme Accounting (fictional)" --evidence "matches ICP: 6 staff, retail clients"
open-gtm prospects move acme --to qualified --evidence "trigger: hiring a bookkeeper (job post 2026-11-10)"
open-gtm prospects list
```

## Monitoring (competitors, trends, quotes, problem signals, comments)

The toolkit never reads X or LinkedIn itself. Claude scans with the session's tools
(signed-in browser, or web search), then records what it found:

```bash
open-gtm watch setup watchlist.json          # competitors, topics, problem phrases, platforms, scan time
open-gtm watch show
open-gtm watch seen https://x.com/someone/status/1234567890123   # already surfaced?
open-gtm watch record-scan scan.json         # validates, deduplicates across days
open-gtm watch digest                        # Markdown digest of the latest scan
open-gtm watch digest --json
open-gtm watch trends --days 7
```

`watchlist.json` (fictional example):

```json
{
  "platforms": {"x": true, "linkedin": true},
  "competitors": [{"name": "RivalBooks", "x_handle": "rivalbooks",
                   "linkedin_url": "https://www.linkedin.com/company/rivalbooks"}],
  "topics": ["reconciliation", "month-end"],
  "problem_phrases": ["bank lines don't match", "month-end takes forever"],
  "voices": [{"name": "Accounting Weekly", "x_handle": "acctweekly", "why": "newsletter our buyers read"}],
  "regions": ["Canada"],
  "proof_points": [],
  "daily_amount": {"quotes": 2, "replies": 5},
  "scan_time": "07:00"
}
```

`scan.json` (fictional example):

```json
{
  "scanned_at": "2026-11-30T12:05:00+00:00",
  "platforms": {
    "x": {"scanned": true, "searches": 6, "posts_opened": 40},
    "linkedin": {"scanned": false, "reason": "signed out", "fix": "sign in to LinkedIn in the browser"}
  },
  "topic_counts": {"reconciliation": 7},
  "below_threshold": 3,
  "posts": [{
    "permalink": "https://x.com/someone/status/1234567890123",
    "kind": "signal",
    "author_description": "bookkeeper at a small firm",
    "summary": "Asks for a faster way to reconcile bank lines at month-end.",
    "problem": "Month-end reconciliation takes a full day",
    "topics": ["reconciliation"],
    "score_breakdown": {"problem": 35, "buyer": 15, "intent": 15, "recency": 15, "reach": 10, "location": 5},
    "reply_draft": "Matching by amount first, then date, clears most of these."
  }, {
    "permalink": "https://x.com/acctweekly/status/1234567890999",
    "kind": "quote",
    "author_description": "accounting newsletter",
    "summary": "Thread arguing small firms lose a day a month to reconciliation.",
    "angle": "How suggest-then-confirm matching handles the awkward lines.",
    "quote_breakdown": {"topic": 30, "audience": 15, "freshness": 15, "author": 10, "angle": 15, "fit": 5},
    "quote_draft": "The day lost is mostly the 40 lines that almost match. Suggest-then-confirm beats auto-approve there."
  }, {
    "permalink": "https://x.com/practiceowner/status/1234567891111",
    "parent_permalink": "https://x.com/acctweekly/status/1234567890999",
    "kind": "comment",
    "author_description": "practice owner, 4 staff",
    "summary": "Replies that their team spends two days on bank reconciliation.",
    "problem": "Bank reconciliation takes their team two days a month",
    "score_breakdown": {"problem": 35, "buyer": 20, "intent": 8, "recency": 15, "reach": 10, "location": 5},
    "reply_draft": "If the mismatches are part-payments, grouping by customer first cuts that a lot."
  }]
}
```

`kind` is `quote` (needs `angle` and `quote_breakdown`), `signal`, `comment`
(needs `parent_permalink`; same score as signals), `competitor` (with
`competitor` naming one from the watchlist), or `other`. For a LinkedIn comment,
use the comment's own link ("Copy link to comment"), which contains both the
post and comment ids. Records are rejected when a link isn't a single post, a summary is
missing or copied at length, engagement numbers have no `observed_at`, a score is
out of range, an X reply draft is over 280 characters, two reply drafts are
identical, a competitor post has a reply draft, a comment under a competitor's
post has a reply draft (insight only there), or a post comes from a platform the
scan says wasn't scanned.

Scores: signals and comments use problem 35, buyer 20, intent 15, recency 15,
reach 10, location 5 (70+ reply, 50–69 worth a look). Quotes use topic 30,
audience 20, freshness 15, author 15, angle 15, fit 5 (60+ quote, 40–59 worth a
look).

## Campaigns, tasks, experiments

```bash
open-gtm campaign create --name "Saturday box" --goal "20 preorders per weekend by 2026-12-20"
open-gtm task "Film the oven clip" --due 2026-11-19 --minutes 30
open-gtm experiment experiment.json            # fields: schemas/experiment.schema.json
open-gtm today                                 # read-only queue
open-gtm review --period weekly
```

## Authorization and actions

```bash
open-gtm auth show
open-gtm auth grant --capabilities messages --granted-by owner --messages-per-day 10 \
  --audience "customers who opted in" --content-policy "approved templates only" --expires-at 2026-12-31T23:59:00-05:00
open-gtm auth grant --capabilities ad_spend --granted-by owner --spend-cap 200 --currency CAD
open-gtm action action.json --dry-run
open-gtm auth revoke --granted-by owner
open-gtm auth log
```

`action.json`: `{"key": "unique-id", "capability": "messages", "summary": "...", "payload": {}}`,
plus `amount` and `currency` for spend. No sending connector ships with the
toolkit, so an authorized action returns `not_configured` until you add one
(`docs/connectors.md`).

## Research

```bash
open-gtm research discover --category playbooks --from-file urls.txt
open-gtm research discover --category tools --sitemap https://example.com/sitemap.xml --max-requests 25
open-gtm research discover --category playbooks --query "local bakery marketing"   # needs a search provider
open-gtm research ingest --resume --max-sources 50 --max-requests 200 --max-runtime 600
open-gtm research review                        # shows pending documents and a template
open-gtm research review --apply reviews.json
open-gtm research coverage
open-gtm research coverage --markdown --out research/CORPUS_STATUS.md
open-gtm research search "local bakery creator campaign"
```

See `docs/research.md` for what each count means.

## Skill

```bash
open-gtm validate
open-gtm package --target claude
open-gtm status
```

Exit codes: `0` success, `1` error, `2` action not completed (blocked, paused,
failed), `3` provider not configured.
