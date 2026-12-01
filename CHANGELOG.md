# Changelog

## 0.1.1 — 2026-11-30

- Skill: business memory now has one location, outside any repository
  (`~/.open-gtm/businesses/<id>/` or `OPEN_GTM_HOME`). Previously the skill
  said to store it inside the project and wrongly described the CLI's copy as
  the same data, which could leave two out-of-sync briefs.
- CI: updated `actions/checkout`, `actions/setup-python`, and
  `actions/upload-artifact` to v7 (Node.js 24; removes deprecation warnings).
  Full Python range (3.10–3.14) runs on Linux; Windows and macOS run a smaller
  set, so a shortage of macOS runners no longer fails the whole run. Added a
  15-minute job timeout, a manual "Run workflow" button, and cancellation of
  superseded runs.

## 0.1.0 — 2026-11-17

First public version.

- Portable skill `open-gtm`: main workflow, 17 reference modules, 13 templates,
  4 fictional worked examples.
- Optional Python toolkit (`open-gtm` CLI, standard library only): private
  business state with provenance, creator import and explainable ranking, creator
  and sales pipelines, campaigns, tasks, experiments, daily queue, reviews,
  authorization scopes with spend/volume caps, idempotent actions and an audit
  log, skill validation and packaging.
- Research pipeline: discovery (file, sitemap, feed; search via a provider
  interface), safe fetching, extraction, page classification, deduplication,
  structured review, coverage report, local search.
- Seed register: 46 excerpt-reviewed sources, 16 claims, 10 tool profiles.
- 34 evaluation scenarios; deterministic test suite.
- Corpus status at release: see `research/CORPUS_STATUS.md`.
