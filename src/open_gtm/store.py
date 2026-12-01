"""Private, per-business state on disk.

Layout (under OPEN_GTM_HOME, default ~/.open-gtm):

    businesses/<business-id>/business.json       brief with provenance
    businesses/<business-id>/<collection>.json   creators, prospects, campaigns,
                                                 experiments, tasks
    businesses/<business-id>/authorization.json  execution scope
    businesses/<business-id>/runs.json           idempotency + spend ledger
    businesses/<business-id>/audit.log.jsonl     append-only activity log

Every state file carries ``"private_state": true`` so packaging can refuse to
ship it. Businesses never share a directory.
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional

from . import SCHEMA_VERSION
from .money import normalize_currency, tz
from .util import home, now_iso, read_json, valid_id, write_json_atomic

COLLECTIONS = ("creators", "prospects", "campaigns", "experiments", "tasks",
               "watch_posts", "watch_scans")
PROVENANCE_KINDS = ("user", "url", "file", "inference")


class StoreError(ValueError):
    pass


def business_dir(business_id: str, root: Optional[Path] = None) -> Path:
    if not valid_id(business_id):
        raise StoreError(
            f"invalid business id {business_id!r}: use lowercase letters, digits, hyphens")
    return (root or home()) / "businesses" / business_id


def list_businesses(root: Optional[Path] = None) -> List[str]:
    base = (root or home()) / "businesses"
    if not base.is_dir():
        return []
    return sorted(p.name for p in base.iterdir() if (p / "business.json").is_file())


def init_business(business_id: str, name: str, *, timezone_name: Optional[str] = None,
                  currency: Optional[str] = None, root: Optional[Path] = None,
                  now: Optional[datetime] = None) -> dict:
    bdir = business_dir(business_id, root)
    if (bdir / "business.json").exists():
        raise StoreError(f"business {business_id!r} already exists")
    if timezone_name:
        tz(timezone_name)
    ts = now_iso(now)
    business = {
        "schema_version": SCHEMA_VERSION, "private_state": True,
        "id": business_id, "name": name,
        "timezone": timezone_name, "currency": normalize_currency(currency) if currency else None,
        "created_at": ts, "updated_at": ts,
        "fields": {}, "hypotheses": [], "lessons": [], "history": [],
    }
    write_json_atomic(bdir / "business.json", business)
    return business


def load_business(business_id: str, root: Optional[Path] = None) -> dict:
    path = business_dir(business_id, root) / "business.json"
    data = read_json(path)
    if data is None:
        raise StoreError(f"business {business_id!r} not found; run `open-gtm init-business`")
    return data


def save_business(business: dict, root: Optional[Path] = None,
                  now: Optional[datetime] = None) -> None:
    business["updated_at"] = now_iso(now)
    business["private_state"] = True
    write_json_atomic(business_dir(business["id"], root) / "business.json", business)


def set_field(business: dict, key: str, value: Any, *, source_kind: str,
              source_ref: Optional[str] = None, now: Optional[datetime] = None) -> dict:
    """Record a fact with provenance. ``value=None`` means unknown (never zero)."""
    if source_kind not in PROVENANCE_KINDS:
        raise StoreError(f"provenance must be one of {PROVENANCE_KINDS}")
    if source_kind in ("url", "file", "inference") and not source_ref:
        raise StoreError(f"provenance '{source_kind}' needs a reference "
                         "(the URL, the file name, or what it was inferred from)")
    business["fields"][key] = {
        "value": value, "source_kind": source_kind, "source_ref": source_ref,
        "is_hypothesis": source_kind == "inference", "recorded_at": now_iso(now)}
    return business


def load_collection(business_id: str, name: str, root: Optional[Path] = None) -> dict:
    if name not in COLLECTIONS:
        raise StoreError(f"unknown collection {name!r}")
    load_business(business_id, root)  # existence check
    path = business_dir(business_id, root) / f"{name}.json"
    return read_json(path, {"schema_version": SCHEMA_VERSION, "private_state": True,
                            "business_id": business_id, "items": {}})


def save_collection(business_id: str, name: str, data: dict,
                    root: Optional[Path] = None) -> None:
    if name not in COLLECTIONS:
        raise StoreError(f"unknown collection {name!r}")
    data["private_state"] = True
    data["business_id"] = business_id
    write_json_atomic(business_dir(business_id, root) / f"{name}.json", data)


def export_business(business_id: str, root: Optional[Path] = None) -> dict:
    """Everything stored for one business, as one JSON-serializable bundle."""
    bdir = business_dir(business_id, root)
    bundle = {"schema_version": SCHEMA_VERSION, "private_state": True,
              "exported_at": now_iso(), "business": load_business(business_id, root),
              "collections": {}, "authorization": read_json(bdir / "authorization.json"),
              "runs": read_json(bdir / "runs.json"), "audit_log": []}
    for name in COLLECTIONS:
        bundle["collections"][name] = load_collection(business_id, name, root)
    log = bdir / "audit.log.jsonl"
    if log.exists():
        with log.open("r", encoding="utf-8") as fh:
            bundle["audit_log"] = [json.loads(line) for line in fh if line.strip()]
    return bundle


def delete_business(business_id: str, root: Optional[Path] = None) -> bool:
    """Permanently remove one business's state. Returns False if absent."""
    bdir = business_dir(business_id, root)
    base = ((root or home()) / "businesses").resolve()
    if not bdir.exists():
        return False
    if base not in bdir.resolve().parents:
        raise StoreError("refusing to delete outside the businesses directory")
    shutil.rmtree(bdir)
    return True
