"""Validate the portable skill and the repository's redistributable data."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

from .jsonschema_lite import validate as validate_schema
from .research.urls import canonicalize

SKILL_NAME = "open-gtm"
# Fields accepted by Claude's skill upload; any other key is rejected there.
ALLOWED_FRONTMATTER = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_NAME = 64
MAX_DESCRIPTION_SPEC = 1024      # Agent Skills specification
MAX_DESCRIPTION_UPLOAD = 200     # Claude custom-skill upload (help center)
MAX_BODY_LINES = 350             # this project's limit; the specification allows 500
CONTRACT_PARTS = ("**Inputs", "**Output", "**Missing-information fallback", "**Applies to",
                  "**Evidence", "**Boundaries")
NO_CONTRACT = {"evidence.md"}
PRIVATE_FILENAMES = {"business.json", "authorization.json", "runs.json", "audit.log.jsonl",
                     "creators.json", "prospects.json", "campaigns.json", "experiments.json",
                     "tasks.json", "corpus.db"}
DATA_SUFFIXES = (".json", ".jsonl", ".ndjson", ".csv", ".txt")
PRIVATE_SUFFIXES = (".db", ".sqlite", ".sqlite3", ".pem", ".key", ".p12")
SECRET_PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9_-]{16,}"), re.compile(r"\bsk-[A-Za-z0-9]{32,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"), re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"),
]
_PATH_REF = re.compile(r"(?<![\w/.-])((?:references|assets|examples)/[A-Za-z0-9._-]+\.[a-z]+)")
_BARE_REF = re.compile(r"`([A-Za-z0-9_-]+\.(?:md|csv))`")
_MD_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def parse_frontmatter(text: str) -> Tuple[Dict[str, object], str, List[str]]:
    """Parse the small YAML subset skills use: ``key: value`` plus one level of
    nesting. Returns (fields, body, errors)."""
    errors: List[str] = []
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text, ["SKILL.md must start with a '---' frontmatter block"]
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return {}, text, ["frontmatter is not closed with '---'"]
    fields: Dict[str, object] = {}
    current = None
    for raw in lines[1:end]:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if "\t" in raw:
            errors.append("frontmatter must not contain tabs")
            continue
        if ":" not in raw:
            errors.append(f"frontmatter line is not 'key: value': {raw!r}")
            continue
        key, value = raw.split(":", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if raw[0] == " ":
            if current is None or not isinstance(fields.get(current), dict):
                errors.append(f"unexpected indented line: {raw!r}")
                continue
            fields[current][key.strip()] = value  # type: ignore[index]
        else:
            current = key.strip()
            fields[current] = value if value else {}
    return fields, "\n".join(lines[end + 1:]), errors


def scan_private(path: Path) -> List[str]:
    """Reasons a file must not ship (private state, secrets, environment files)."""
    problems: List[str] = []
    name = path.name
    if name == ".env" or name.startswith(".env."):
        if name != ".env.example":
            problems.append("environment file")
    if name in PRIVATE_FILENAMES or name.endswith(PRIVATE_SUFFIXES):
        problems.append("private state or credential file")
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return problems
    if path.suffix.lower() in DATA_SUFFIXES and re.search(r'"private_state"\s*:\s*true', text):
        problems.append("contains business state (private_state marker)")
    for rx in SECRET_PATTERNS:
        if rx.search(text):
            problems.append("contains something that looks like a secret")
            break
    return problems


def validate_skill(skill_dir: Path) -> Tuple[List[str], List[str]]:
    """Return (errors, warnings) for the skill folder."""
    errors: List[str] = []
    warnings: List[str] = []
    skill_dir = Path(skill_dir)
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{skill_md} not found"], warnings
    fields, body, fm_errors = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
    errors.extend(fm_errors)

    extra = set(fields) - ALLOWED_FRONTMATTER
    if extra:
        errors.append(f"frontmatter fields not accepted by Claude's skill upload: {sorted(extra)}")
    name = fields.get("name")
    if not isinstance(name, str) or not name:
        errors.append("frontmatter 'name' is required")
    else:
        if not NAME_RE.match(name) or len(name) > MAX_NAME:
            errors.append("name must be 1-64 lowercase letters, digits, and single hyphens")
        if name != skill_dir.name:
            errors.append(f"name '{name}' must match the folder name '{skill_dir.name}'")
    desc = fields.get("description")
    if not isinstance(desc, str) or not desc:
        errors.append("frontmatter 'description' is required")
    elif len(desc) > MAX_DESCRIPTION_SPEC:
        errors.append(f"description is {len(desc)} characters; the specification allows {MAX_DESCRIPTION_SPEC}")
    elif len(desc) > MAX_DESCRIPTION_UPLOAD:
        errors.append(f"description is {len(desc)} characters; Claude's skill upload allows "
                      f"{MAX_DESCRIPTION_UPLOAD}")
    body_lines = len(body.splitlines())
    if body_lines > MAX_BODY_LINES:
        errors.append(f"SKILL.md body is {body_lines} lines; keep it under {MAX_BODY_LINES}")

    known = {p.name: p for p in skill_dir.rglob("*") if p.is_file()}
    for path in sorted(skill_dir.rglob("*")):
        rel = path.relative_to(skill_dir)
        if path.is_symlink():
            errors.append(f"{rel}: symbolic links are not allowed in the skill")
            continue
        if not path.is_file():
            continue
        if len(rel.parts) > 2:
            errors.append(f"{rel}: keep files one level deep from SKILL.md")
        for problem in scan_private(path):
            errors.append(f"{rel}: {problem}; it must not be in the skill package")
        if path.suffix != ".md":
            continue
        text = path.read_text(encoding="utf-8")
        if "../" in text:
            errors.append(f"{rel}: refers to a path outside the skill ('../')")
        for ref in set(_PATH_REF.findall(text)):
            if not (skill_dir / ref).is_file():
                errors.append(f"{rel}: reference '{ref}' does not exist")
        for ref in set(_BARE_REF.findall(text)):
            if ref not in known:
                errors.append(f"{rel}: mentions `{ref}`, which is not in the skill")
        for target in set(_MD_LINK.findall(text)):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
                continue
            if not (path.parent / target.split("#")[0]).exists():
                errors.append(f"{rel}: link target '{target}' does not exist")
        if rel.parts[0] == "references" and path.name not in NO_CONTRACT:
            if "## Contract" not in text:
                errors.append(f"{rel}: missing '## Contract' section")
            for part in CONTRACT_PARTS:
                if part not in text:
                    errors.append(f"{rel}: contract is missing {part.strip('*')}")
        if rel.parts[0] == "examples" and not re.search(r"synthetic|fictional", text[:600], re.I):
            errors.append(f"{rel}: examples must be clearly labeled synthetic/fictional near the top")
    for folder in ("references", "assets", "examples"):
        if not (skill_dir / folder).is_dir():
            warnings.append(f"no {folder}/ folder")
    return errors, warnings


SEED_FILES = {"sources.json": ("sources", "source"), "claims.json": ("claims", "claim"),
              "tools.json": ("tools", "tool")}


def validate_repo(root: Path) -> Tuple[List[str], List[str], dict]:
    """Validate schemas, seed data, and evaluation fixtures. Returns
    (errors, warnings, summary)."""
    errors: List[str] = []
    warnings: List[str] = []
    summary: dict = {}
    root = Path(root)
    schemas: Dict[str, dict] = {}
    for path in sorted((root / "schemas").glob("*.schema.json")):
        try:
            schemas[path.name.split(".")[0]] = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"schemas/{path.name}: invalid JSON ({exc})")
    summary["schemas"] = len(schemas)
    if not schemas:
        errors.append("no schemas found in schemas/")

    seed: Dict[str, list] = {}
    for filename, (key, schema_name) in SEED_FILES.items():
        path = root / "data" / "seed" / filename
        if not path.is_file():
            errors.append(f"data/seed/{filename} is missing")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"data/seed/{filename}: invalid JSON ({exc})")
            continue
        items = data.get(key, [])
        seed[key] = items
        summary[f"seed_{key}"] = len(items)
        ids = [i.get("id") for i in items]
        if len(ids) != len(set(ids)):
            errors.append(f"data/seed/{filename}: duplicate ids")
        schema = schemas.get(schema_name)
        for item in items:
            if schema:
                for err in validate_schema(item, schema):
                    errors.append(f"data/seed/{filename} [{item.get('id')}]: {err}")
        for problem in scan_private(path):
            errors.append(f"data/seed/{filename}: {problem}")

    source_ids = {s.get("id") for s in seed.get("sources", [])}
    claim_ids = {c.get("id") for c in seed.get("claims", [])}
    canon_seen: Dict[str, str] = {}
    for src in seed.get("sources", []):
        try:
            canon = canonicalize(src.get("original_url", ""))
        except ValueError:
            errors.append(f"seed source {src.get('id')}: original_url is not a valid http(s) URL")
            continue
        if canon != src.get("canonical_url"):
            errors.append(f"seed source {src.get('id')}: canonical_url does not match canonicalize(original_url)")
        if canon in canon_seen:
            errors.append(f"seed sources {canon_seen[canon]} and {src.get('id')} are the same document")
        canon_seen[canon] = src.get("id")
        for cid in src.get("claim_ids") or []:
            if cid not in claim_ids:
                errors.append(f"seed source {src.get('id')}: unknown claim id {cid}")
    for claim in seed.get("claims", []):
        for sid in claim.get("source_ids") or []:
            if sid not in source_ids:
                errors.append(f"seed claim {claim.get('id')}: unknown source id {sid}")
    for tool in seed.get("tools", []):
        for sid in tool.get("source_ids") or []:
            if sid not in source_ids:
                errors.append(f"seed tool {tool.get('id')}: unknown source id {sid}")
        if tool.get("verification_level") == "hands-on-tested":
            errors.append(f"seed tool {tool.get('id')}: seed tools were not hands-on tested")

    scen_path = root / "evals" / "scenarios.json"
    if scen_path.is_file():
        try:
            scenarios = json.loads(scen_path.read_text(encoding="utf-8")).get("scenarios", [])
        except json.JSONDecodeError as exc:
            scenarios = []
            errors.append(f"evals/scenarios.json: invalid JSON ({exc})")
        summary["eval_scenarios"] = len(scenarios)
        if len(scenarios) < 30:
            errors.append(f"evals/scenarios.json has {len(scenarios)} scenarios; at least 30 are required")
        ids = [s.get("id") for s in scenarios]
        if len(ids) != len(set(ids)):
            errors.append("evals/scenarios.json: duplicate scenario ids")
        for s in scenarios:
            for key in ("id", "title", "business_type", "capability", "prompt", "rubric",
                        "blocking_failures", "check"):
                if not s.get(key):
                    errors.append(f"eval scenario {s.get('id')}: missing '{key}'")
            if s.get("check") not in ("deterministic", "model", "both"):
                errors.append(f"eval scenario {s.get('id')}: check must be deterministic, model, or both")
            if s.get("check") in ("deterministic", "both") and not s.get("tests"):
                errors.append(f"eval scenario {s.get('id')}: deterministic checks must name their tests")
    else:
        warnings.append("evals/scenarios.json not found")
    return errors, warnings, summary
