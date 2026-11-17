"""Fail if any tracked file looks like it contains a secret or private state.

Usage: python scripts/check_secrets.py   (from the repository root)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from open_gtm.skillcheck import scan_private  # noqa: E402

ALLOW = {".env.example"}


def tracked_files():
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True,
                             capture_output=True).stdout.decode()
        return [ROOT / p for p in out.split("\0") if p]
    except (OSError, subprocess.CalledProcessError):
        return [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]


def main() -> int:
    problems = []
    for path in tracked_files():
        if path.name in ALLOW or not path.is_file():
            continue
        if path.name == "skillcheck.py" or "tests" in path.relative_to(ROOT).parts:
            continue  # contain detection patterns and synthetic fixtures by design
        for reason in scan_private(path):
            problems.append(f"{path.relative_to(ROOT)}: {reason}")
    for p in problems:
        print(p)
    print("secret scan:", "FAILED" if problems else "clean")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
