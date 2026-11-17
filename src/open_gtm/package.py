"""Build the uploadable skill ZIP and verify it.

The ZIP contains exactly one top-level folder, ``open-gtm/``, holding SKILL.md and
its references, assets, and examples. Private state, environment files, caches,
and temporary files never ship: packaging fails if any are found.
"""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path, PurePosixPath
from typing import List

from . import SCHEMA_VERSION, __version__
from .adapters import UnsupportedOperation
from .skillcheck import SKILL_NAME, scan_private, validate_skill

TARGETS = ("claude",)
SKIP_NAMES = {".DS_Store", "Thumbs.db"}
SKIP_DIRS = {"__pycache__", ".git", ".open-gtm", "node_modules", ".cache", "cache", "tmp"}
SKIP_SUFFIXES = (".pyc", ".pyo", ".tmp", ".swp", ".log", ".bak", "~")
MAX_FILE_BYTES = 1_000_000
FIXED_TIME = (2026, 1, 1, 0, 0, 0)   # reproducible archives


class PackageError(RuntimeError):
    def __init__(self, problems: List[str]):
        self.problems = problems
        super().__init__("package validation failed:\n- " + "\n- ".join(problems))


def unsafe_member(name: str, top: str = SKILL_NAME) -> str:
    """Return a reason if a ZIP member path is unsafe, else ''."""
    if "\\" in name or name.startswith("/") or (len(name) > 1 and name[1] == ":"):
        return "absolute or backslash path"
    parts = PurePosixPath(name).parts
    if any(p in ("..", ".") for p in parts):
        return "path traversal segment"
    if not parts or parts[0] != top:
        return f"outside the '{top}/' folder"
    if "\x00" in name:
        return "NUL byte in name"
    return ""


def collect_files(skill_dir: Path) -> List[Path]:
    problems: List[str] = []
    files: List[Path] = []
    for path in sorted(skill_dir.rglob("*")):
        rel = path.relative_to(skill_dir)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.is_symlink():
            problems.append(f"{rel}: symbolic link")
            continue
        if not path.is_file():
            continue
        private = scan_private(path)
        if private:
            problems.append(f"{rel}: {'; '.join(private)}")
            continue
        if path.name in SKIP_NAMES or path.name.endswith(SKIP_SUFFIXES):
            continue
        if path.name.startswith("."):
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            problems.append(f"{rel}: larger than {MAX_FILE_BYTES} bytes; large corpora do not ship in the skill")
            continue
        files.append(path)
    if problems:
        raise PackageError(problems)
    return files


def verify_zip(zip_path: Path) -> dict:
    """Check an archive's structure. Raises PackageError on any problem."""
    problems: List[str] = []
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        for name in names:
            reason = unsafe_member(name)
            if reason:
                problems.append(f"{name!r}: {reason}")
            mode = zf.getinfo(name).external_attr >> 16
            if mode and (mode & 0o170000) == 0o120000:
                problems.append(f"{name!r}: symbolic link")
        if f"{SKILL_NAME}/SKILL.md" not in names:
            problems.append(f"missing {SKILL_NAME}/SKILL.md")
        if len(names) != len(set(names)):
            problems.append("duplicate member names")
        bad = zf.testzip()
        if bad:
            problems.append(f"corrupt member {bad}")
    if problems:
        raise PackageError(problems)
    return {"files": len(names), "names": sorted(names)}


def build_package(repo_root: Path, target: str = "claude", out_dir: Path = None) -> dict:
    if target not in TARGETS:
        raise UnsupportedOperation(f"unsupported package target {target!r}; supported: {TARGETS}")
    repo_root = Path(repo_root)
    skill_dir = repo_root / "skills" / SKILL_NAME
    errors, warnings = validate_skill(skill_dir)
    if errors:
        raise PackageError(errors)
    files = collect_files(skill_dir)
    out_dir = Path(out_dir) if out_dir else repo_root / "dist"
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / f"{SKILL_NAME}-skill.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            arcname = f"{SKILL_NAME}/{path.relative_to(skill_dir).as_posix()}"
            reason = unsafe_member(arcname)
            if reason:
                raise PackageError([f"{arcname!r}: {reason}"])
            info = zipfile.ZipInfo(arcname, date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, path.read_bytes())
    listing = verify_zip(zip_path)
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    return {"schema_version": SCHEMA_VERSION, "version": __version__, "target": target,
            "path": str(zip_path), "files": listing["files"], "bytes": zip_path.stat().st_size,
            "sha256": digest, "warnings": warnings}
