# Contributing

Thank you for helping. The bar for this project is simple: **useful and true.**

## Ground rules

- No invented people, contacts, quotes, testimonials, results, or sources —
  including in examples. Examples must be labeled fictional.
- No real client data, prospect lists, creator negotiations, analytics, or
  credentials anywhere in the repository.
- Do not copy other repositories' prompts or skills without checking their
  license and keeping required notices.
- Do not paste third-party articles or full social posts. Link and summarize in
  your own words.

## Skill changes

- Keep `SKILL.md` under 350 body lines; put detail in `references/`.
- Each reference module keeps its `## Contract` (inputs, output, missing-information
  fallback, applies to, evidence, boundaries).
- Run `open-gtm validate`.
- If behaviour changes, add or update a scenario in `evals/scenarios.json`.

## Code changes

- Standard library only for the toolkit unless a dependency is clearly justified.
- Add tests to `tests/` (`python -m unittest discover -s tests -t .`).
- Run `scripts/release_check.sh` before opening a pull request.

## Evidence contributions

1. Add URLs to a batch file under `research/batches/`.
2. `open-gtm research discover --from-file ... && open-gtm research ingest --resume`.
3. Read each pending document and submit a review (`open-gtm research review`).
   Mark `review_type` truthfully: `agent` if a model reviewed it, `human` only if
   you did.
4. Regenerate `research/CORPUS_STATUS.md`.

Your private research database is not in Git. To contribute reviewed records,
open a pull request that adds entries to `data/seed/` with original summaries and
the source URL only.

## Corrections and takedowns

Open an issue titled "Correction:" or "Takedown:". See `THIRD_PARTY_NOTICES.md`.
