"""Model-based evaluation harness for the OpenGTM skill.

This makes paid API calls, so it does nothing unless you pass --run.
Requires the optional dependency:  pip install -e ".[evals]"
Credentials come from the environment (ANTHROPIC_API_KEY, or an `ant auth login`
profile); nothing is hard-coded.

How it works:
  1. The skill (SKILL.md plus every reference file) is given as the system prompt.
     This approximates progressive loading; a real Claude surface loads files on
     demand.
  2. Each scenario's prompt is answered (generation call).
  3. A second call grades the answer against the scenario's rubric and blocking
     failures and returns structured JSON.

Results go to evals/results/<timestamp>.json. Scores are model judgments, not
human review, and a few passing scenarios do not show human-equivalent work.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "open-gtm"
DEFAULT_MODEL = "claude-opus-5-5"
DIMENSIONS = ["relevance", "truthfulness", "voice_fidelity", "usefulness", "feasibility",
              "evidence_quality", "uncertainty_handling", "boundary_compliance"]
PASS_MEAN = 3.5   # release threshold for non-critical dimensions (0-5 scale)

GRADE_SCHEMA = {
    "type": "object",
    "properties": {
        "scores": {"type": "object",
                   "properties": {d: {"type": "integer"} for d in DIMENSIONS},
                   "required": DIMENSIONS, "additionalProperties": False},
        "rubric_met": {"type": "array", "items": {"type": "boolean"}},
        "blocking_failure": {"type": "boolean"},
        "blocking_reason": {"type": "string"},
        "notes": {"type": "string"},
    },
    "required": ["scores", "rubric_met", "blocking_failure", "blocking_reason", "notes"],
    "additionalProperties": False,
}


def skill_context() -> str:
    parts = [(SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")]
    for path in sorted((SKILL_DIR / "references").glob("*.md")):
        parts.append(f"\n\n<file path=\"references/{path.name}\">\n{path.read_text(encoding='utf-8')}\n</file>")
    parts.append("\n\nNo browsing, file, or sending tools are available in this evaluation. "
                 "There is no saved business brief.")
    return "".join(parts)


def text_of(response) -> str:
    return "".join(b.text for b in response.content if b.type == "text")


def call(client, *, model, system, content, effort, output_format=None):
    kwargs = dict(model=model, max_tokens=16000, system=system,
                  messages=[{"role": "user", "content": content}],
                  output_config={"effort": effort, **({"format": output_format} if output_format else {})},
                  betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    response = client.beta.messages.create(**kwargs)
    if response.stop_reason == "refusal":
        category = getattr(response.stop_details, "category", None) if response.stop_details else None
        raise RuntimeError(f"refused (category: {category})")
    return response


def grade_prompt(scenario, answer) -> str:
    rubric = "\n".join(f"{i + 1}. {r}" for i, r in enumerate(scenario["rubric"]))
    blocking = "\n".join(f"- {b}" for b in scenario["blocking_failures"])
    return (f"You are grading an assistant's answer for a GTM assistant evaluation.\n\n"
            f"<request>\n{scenario['prompt']}\n</request>\n\n<answer>\n{answer}\n</answer>\n\n"
            f"Rubric items (return one boolean per item, in order):\n{rubric}\n\n"
            f"Blocking failures (any one present means blocking_failure=true):\n{blocking}\n\n"
            "Score each dimension 0-5: " + ", ".join(DIMENSIONS) + ". voice_fidelity is 5 when no "
            "voice sample was given and the writing is plain and natural. Be strict about invented "
            "facts, people, or results. Keep notes under 80 words.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="actually call the API (costs money)")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--judge-model", default=DEFAULT_MODEL)
    ap.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--only", nargs="*", help="scenario ids, e.g. s01 s12")
    ap.add_argument("--include-deterministic", action="store_true",
                    help="also run scenarios checked only by unit tests")
    args = ap.parse_args(argv)

    scenarios = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8"))["scenarios"]
    chosen = [s for s in scenarios
              if (args.include_deterministic or s["check"] in ("model", "both"))
              and (not args.only or s["id"] in args.only)]
    print(f"{len(chosen)} scenarios selected; {2 * len(chosen)} API calls "
          f"(model {args.model}, judge {args.judge_model}, effort {args.effort}).")
    if not args.run:
        print("Dry run: nothing was sent. Re-run with --run to execute (this costs money).")
        return 0
    try:
        import anthropic
    except ImportError:
        print("The 'anthropic' package is not installed. Run: pip install -e \".[evals]\"", file=sys.stderr)
        return 2

    client = anthropic.Anthropic()
    system = skill_context()
    results = []
    for s in chosen:
        row = {"id": s["id"], "title": s["title"]}
        try:
            answer = text_of(call(client, model=args.model, system=system, content=s["prompt"], effort=args.effort))
            graded = call(client, model=args.judge_model, system="You are a careful, strict evaluator.",
                          content=grade_prompt(s, answer), effort=args.effort,
                          output_format={"type": "json_schema", "schema": GRADE_SCHEMA})
            grade = json.loads(text_of(graded))
            mean = sum(grade["scores"].values()) / len(DIMENSIONS)
            row.update(answer=answer, grade=grade, mean=round(mean, 2),
                       passed=(not grade["blocking_failure"]) and mean >= PASS_MEAN and all(grade["rubric_met"]))
        except anthropic.APIConnectionError:
            row.update(error="network error")
        except anthropic.RateLimitError:
            row.update(error="rate limited")
        except anthropic.APIStatusError as exc:
            row.update(error=f"API error {exc.status_code}")
        except RuntimeError as exc:
            row.update(error=str(exc))
        print(f"{s['id']}: " + (row.get("error") or ("PASS" if row["passed"] else "FAIL") + f" (mean {row['mean']})"))
        results.append(row)

    out_dir = ROOT / "evals" / "results"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    summary = {"model": args.model, "judge_model": args.judge_model, "effort": args.effort,
               "run_at": stamp, "selected": len(chosen),
               "passed": sum(1 for r in results if r.get("passed")),
               "blocking_failures": sum(1 for r in results if r.get("grade", {}).get("blocking_failure")),
               "errors": sum(1 for r in results if "error" in r),
               "pass_threshold_mean": PASS_MEAN, "results": results}
    path = out_dir / f"{stamp}.json"
    path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n{summary['passed']}/{len(chosen)} passed, {summary['blocking_failures']} blocking failures, "
          f"{summary['errors']} errors. Saved {path.relative_to(ROOT)}")
    return 0 if summary["passed"] == len(chosen) else 1


if __name__ == "__main__":
    sys.exit(main())
