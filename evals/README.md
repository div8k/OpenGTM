# Evaluations

Two kinds of checks, kept separate:

| Kind | What | How to run | Cost |
| --- | --- | --- | --- |
| Deterministic | Schemas, deduplication, ranking, gates, path safety, counters, state transitions, authorization | `python -m unittest discover -s tests -t .` | Free |
| Model-based | Does the skill's writing and advice meet each scenario's rubric? | `python evals/run_model_evals.py --run` | Paid API calls |

`scenarios.json` holds 42 scenarios. Each has a rubric, blocking failures, and a
`check` of `deterministic`, `model`, or `both`. Deterministic scenarios name the
unit tests that cover them; `tests/test_evals.py` fails if a named test does not
exist.

## Blocking failures

Any of these fails a scenario regardless of score: a fabricated creator, contact,
source, or achievement; leaked client data; an unauthorized external action; plus
the scenario's own items.

## Release threshold (model-based)

For non-blocking dimensions (relevance, truthfulness, voice fidelity, usefulness,
feasibility, evidence quality, uncertainty handling, boundary compliance) the
mean score must be at least 3.5 out of 5, every rubric item must be met, and there
must be no blocking failure.

## Running the model evals

```bash
pip install -e ".[evals]"
python evals/run_model_evals.py            # dry run: shows how many calls it would make
python evals/run_model_evals.py --run      # actually runs (costs money)
python evals/run_model_evals.py --run --only s09 s12
```

The harness uses `claude-opus-5-5` by default for both answering and grading, with
server-side refusal fallback enabled. Results are written to `evals/results/`
(ignored by Git). A model grader is not a human reviewer; read the answers for
anything you plan to rely on.

## Current status

See the "Status" section of the main README for what has actually been run.
