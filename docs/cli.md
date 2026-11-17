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
