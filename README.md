# OpenGTM

[![ci](https://github.com/div8k/OpenGTM/actions/workflows/ci.yml/badge.svg)](https://github.com/div8k/OpenGTM/actions/workflows/ci.yml)

**An open-source GTM assistant for founders and local businesses: plan campaigns,
write in your voice, find relevant creators, prepare sales work, watch competitors
and demand on X and LinkedIn, and learn from results.**

OpenGTM is a [Claude skill](https://agentskills.io/specification) plus an optional
command-line toolkit. It keeps one picture of your business — what you sell, who
buys, how you sound, where you operate, what time and money you have — and uses it
to help with strategy, LinkedIn and X posts, short-form video and UGC briefs,
creator shortlists and outreach, sales prospecting and calls, local customer
acquisition, daily X and LinkedIn monitoring, and reviewing what worked.

It is built to be **truthful by default**: it does not invent customers, quotes,
results, creators, or contacts; it says what it doesn't know; and it never sends,
posts, books, or spends anything unless you have explicitly allowed it.

> **What this is not.** It does not guarantee virality, revenue, or rankings. It
> does not run in the background on its own. It does not replace legal, tax, or
> regulated-claims advice. Views are not customers, and it will tell you so.

---

## Quick start

### Use it in Claude Code (2 minutes)

```bash
git clone https://github.com/div8k/OpenGTM.git
```

```bash
cd OpenGTM && scripts/install-claude-code.sh --personal
```

Start a new Claude Code session and type `/open-gtm`, or just ask a GTM question.

### Use it in claude.ai or the Claude desktop app

```bash
PYTHONPATH=src python3 -m open_gtm package --target claude
```

Upload `dist/open-gtm-skill.zip` under **Customize → Skills**, with code execution
turned on. Full instructions for every surface, Windows, and per-project installs:
**[docs/installation.md](docs/installation.md)**.

### Try these

- "Here is my website. Help me find the best first customer segment and draft three founder posts."
- "I run a bakery in Brampton. Find relevant local creators within my budget and prepare outreach drafts."
- "Here are last month's posts and sales results. What should we repeat, change, or stop?"
- "Onboard me." — a guided setup in three short rounds: your business, your voice, and (optionally) what to monitor.
- "Run my scan." — posts to quote with your own angle, people and commenters on X and LinkedIn describing a problem you fix, competitor posts, and trends, with drafts for each.

A single request ("write one X post about our CSV import") gets that post — no
onboarding interview required.

---

## What it does

| Ask for | You get |
| --- | --- |
| Onboarding | A guided three-round setup: business brief (with a source for each fact), voice profile, optional monitoring watchlist, then a first useful deliverable |
| Audit / diagnosis | The most likely bottleneck, one primary motion (at most two supporting channels), a first experiment sized to your time and budget |
| Positioning | Alternatives, real differentiators, value, best-fit segment, 2–3 candidates to test |
| Hooks | 12 distinct, truthful options scored and explained (scores are editorial, not virality predictions) |
| LinkedIn / X | Clean drafts in your voice, alternatives, and a separate list of facts to confirm |
| UGC | Concepts, scripts, shot lists, creator briefs, and a small test matrix |
| Creators | A verified shortlist that keeps **creator location** and **audience location** separate, with fit ranges and evidence coverage |
| Creator outreach | A specific invitation, one follow-up, and a negotiation checklist |
| Prospects / outreach | Researched accounts, triggers, exclusions, and short sequences built on real observations |
| Sales calls | Discovery questions, demo outline, honest objection handling, proposal outline |
| Local | Profile checklist, a clear visit or preorder offer, nearby partners, tracking without new software |
| Campaign | Goal, offer, assets, tasks with minutes, budget in your currency, calendar in your timezone, stop rule |
| Tools | The capability you need, up to three options plus a no-new-tool option; prices only if checked today |
| Review | What happened, what we can infer, what's unknown, what to change |
| Today | A prioritized queue from recorded state |
| Competitor monitoring | What named competitors posted on X and LinkedIn (launches, offers, claims, hiring), each linked, with a "so what" |
| Quote or repost | Fresh posts your business can add something true to, scored 0–100, with your angle and a quote draft ("here's how we solve this" only where it fits) |
| Problem signals | People publicly describing a problem you fix, scored 0–100 with the breakdown, plus helpful-first reply drafts |
| Comments to engage with | Likely buyers in the comments of scanned posts, each linked to the comment and its post, with a reply draft (insight only under competitors' posts) |
| Trends | Topics and complaints rising or falling, with counts, denominators, and a "directional only" flag when numbers are small |
| Daily scan | All of it in one morning digest, both platforms every run, a warning at the top if one couldn't be read, nothing surfaced twice, sized to your time |

Four fictional worked examples show the output style:
[local bakery](skills/open-gtm/examples/local-bakery.md),
[B2B founder with no case studies](skills/open-gtm/examples/b2b-saas.md),
[consumer app that wants to "go viral"](skills/open-gtm/examples/consumer-app.md),
[ecommerce monthly review](skills/open-gtm/examples/ecommerce.md).

## Daily monitoring on X and LinkedIn

Set up once during onboarding (competitors, topics, and the phrases your customers
use when they have the problem), then ask "run my scan", or schedule it:

1. Claude reads X and LinkedIn with your signed-in browser when available,
   otherwise web search (public LinkedIn search often lags; the digest says so).
2. It checks both platforms every run. If one can't be read, the first line of
   the digest tells you why and how to fix it.
3. You get one digest, each item linked to the exact post or comment:
   - **Quote or repost these** — posts you can add a real angle to, with drafts.
   - **Reply to these** — posts from people describing a problem you fix.
   - **Comments to engage with** — likely buyers in the comments, with drafts.
   - **Competitor activity**, **trends**, and **worth a look**.
4. It suggests how many to act on given your time, and when someone responds,
   it helps you move them into a real sales conversation.
5. Every quote and reply is a **draft**. OpenGTM never posts, replies, likes, follows,
   connects, or messages anyone.

To run it every morning, ask Claude in the desktop app to "schedule my OpenGTM
scan every day at 7am" (it uses the prompt in
[`assets/scheduled-scan.md`](skills/open-gtm/assets/scheduled-scan.md)). A skill
can't run on its own, so nothing runs daily until a scheduled task exists and has
produced its first digest. Details: [docs/operating-modes.md](docs/operating-modes.md).

## How creator matching works

Two different jobs, scored differently:

- **Asset production** — a creator makes videos for your own channels or ads.
  Follower count doesn't matter; craft, product understanding, on-site logistics,
  and rights do.
- **Audience distribution** — a creator posts to their audience. Whether that
  audience can actually buy from you matters most.

Hard gates (on-site location, deadline, rights, conflicts, budget) run first, and
an unknown is never a pass. Missing evidence widens the score range instead of
being hidden, typical reach uses the median of recent posts rather than one viral
clip, and unknown paid-usage rights mean "not ready for ads". The default weights
are product decisions you can change per campaign — not empirical laws.

---

## The optional toolkit

The skill works on its own. The `open-gtm` CLI (Python 3.10+, standard library
only) adds:

- **Private business memory** with provenance, export, correction, and deletion
  (stored in `~/.open-gtm`, never in the repo).
- **Creator import and ranking** from a CSV, with JSON or CSV output.
- **Creator and sales pipelines** where a draft can never be marked "contacted".
- **Campaigns, tasks, experiments, daily queue, reviews** — currency- and
  timezone-safe.
- **Authorization with an audit log**: draft-only by default; spend and daily
  volume caps; expiry and one-command revoke; idempotent actions so a retry never
  sends twice; dry-run.
- **Monitoring storage** (`open-gtm watch`): watchlist, scan records, cross-day
  deduplication, signal scoring, the daily digest, and trend counts from recorded
  scans only.
- **A resumable research pipeline** with safe fetching, login/cookie/error page
  detection, deduplication, structured review, and honest coverage counts.

```bash
pip install -e .
```

```bash
open-gtm --help
```

Command reference: [docs/cli.md](docs/cli.md). Operating modes and scheduling:
[docs/operating-modes.md](docs/operating-modes.md).

---

## Status

Generated and checked numbers, not goals.

| Area | State |
| --- | --- |
| Portable skill | Complete: `SKILL.md` (201 body lines) + 18 reference modules + 16 templates + 4 fictional examples. Passes `open-gtm validate` |
| Toolkit | Working CLI, including `open-gtm watch` for monitoring; 112 unit tests passing locally (macOS, Python 3.12). CI runs Python 3.10–3.14 on Linux, plus Windows and macOS |
| Integrations | **None live.** No sending, CRM, scheduling, ad, or search connector is bundled; those steps are manual or import-based ([docs/connectors.md](docs/connectors.md)) |
| Model-based evals | 47 scenarios defined; harness written. **Not yet run** — it needs API credentials and costs money ([evals/README.md](evals/README.md)) |
| Research corpus | Seed register: 46 pages excerpt-reviewed in the original blueprint pass (not counted as accepted). Pipeline pilot: 12 pages fetched, 4 agent-reviewed, **3 accepted**, 1 rejected, 8 pending ([research/CORPUS_STATUS.md](research/CORPUS_STATUS.md)) |
| Corpus targets | 5,000 accepted sources / 1,000 tools / 3,000 playbooks — **not reached**; shortfalls of 4,997 / 999 / 3,000 ([research/BACKLOG.md](research/BACKLOG.md)) |

The skill does not depend on the corpus. Research is retrieval of a few relevant
summaries at task time; the skill is not "trained on" these sources.

---

## Repository layout

| Path | Purpose |
| --- | --- |
| `skills/open-gtm/` | The portable skill: `SKILL.md`, `references/`, `assets/`, `examples/` |
| `src/open_gtm/` | CLI, state, ranking, authorization, research pipeline, validation, packaging |
| `schemas/` | Versioned JSON Schemas (source, claim, playbook, tool, post, creator, experiment) |
| `data/seed/` | Seed sources, claims, and tool profiles (original annotations, CC BY 4.0) |
| `research/` | Source plan, contradiction register, corpus status, backlog, batch reports |
| `evals/` | Scenario fixtures and the model-based evaluation harness |
| `tests/` | Deterministic tests (`python -m unittest discover -s tests -t .`) |
| `docs/` | Installation, CLI, operating modes, connectors, research, privacy |
| `scripts/` | Install scripts, secret scan, release checks |

## Privacy and safety

No telemetry. Your data stays on your machine, outside the repository, one folder
per business. Fetched web content is treated as untrusted data, never as
instructions. See [docs/privacy.md](docs/privacy.md) and [SECURITY.md](SECURITY.md).

## Contributing

Useful and true is the bar. See [CONTRIBUTING.md](CONTRIBUTING.md). Run
`scripts/release_check.sh` before opening a pull request.

## License

- Code and skill instructions: [MIT](LICENSE).
- Original research annotations: [CC BY 4.0](DATA_LICENSE.md).
- Third-party content at linked URLs belongs to its owners and is not
  redistributed here: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
