"""Small shared helpers. Standard library only."""
from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


def home() -> Path:
    """Private state directory. Never inside the repository by default."""
    env = os.environ.get("OPEN_GTM_HOME")
    return Path(env).expanduser() if env else Path.home() / ".open-gtm"


def now_iso(now: Optional[datetime] = None) -> str:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_iso(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(text: str, max_len: int = 48) -> str:
    slug = _SLUG_RE.sub("-", text.lower()).strip("-")[:max_len].strip("-")
    return slug or "item"


_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def valid_id(value: str) -> bool:
    """IDs are used as directory names, so they must be strictly safe."""
    return bool(_ID_RE.match(value)) and ".." not in value


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json_atomic(path: Path, data: Any) -> None:
    """Write via a temp file and rename so an interrupted run never leaves a
    half-written state file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def find_repo_root(start: Optional[Path] = None) -> Optional[Path]:
    """Locate the repository (the folder containing skills/open-gtm/SKILL.md)."""
    candidates = []
    cur = (start or Path.cwd()).resolve()
    candidates.extend([cur, *cur.parents])
    pkg = Path(__file__).resolve()
    candidates.extend(pkg.parents)
    for cand in candidates:
        if (cand / "skills" / "open-gtm" / "SKILL.md").is_file():
            return cand
    return None


def split_multi(value: Optional[str]) -> list:
    """Split a ';'-separated CSV cell into trimmed non-empty parts."""
    if not value:
        return []
    return [p.strip() for p in str(value).split(";") if p.strip()]


def tri_state(value: Optional[str]) -> Optional[bool]:
    """'yes'/'no'/'' -> True/False/None. None means unknown, never 'no'."""
    if value is None:
        return None
    v = str(value).strip().lower()
    if v in ("yes", "y", "true", "1"):
        return True
    if v in ("no", "n", "false", "0"):
        return False
    return None
