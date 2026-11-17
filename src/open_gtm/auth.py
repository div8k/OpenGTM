"""Authorization scope, guarded action execution, and the audit log.

Default authority is draft-only. Permission to research or draft never implies
permission to send or spend. Every external action goes through ``execute_action``,
which enforces: scope, expiry, revocation, spend and volume caps, idempotency (a
retry never repeats a completed or in-flight action), a retry limit, dry-run, and
an append-only audit log.
"""
from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Iterator, List, Optional

from . import SCHEMA_VERSION
from .adapters import MANUAL_HINTS, ActionAdapter, get_action_adapter
from .money import Money, local_date, normalize_currency
from .store import business_dir, load_business
from .util import now_iso, parse_iso, read_json, write_json_atomic

EXTERNAL_CAPABILITIES = ("crm_updates", "scheduling", "messages", "ad_spend",
                         "creator_contracting")
CAPABILITIES = ("drafting",) + EXTERNAL_CAPABILITIES
SPEND_CAPABILITIES = ("ad_spend", "creator_contracting")
DEFAULT_MAX_ATTEMPTS = 3
LOCK_STALE_SECONDS = 15 * 60


class LockHeld(RuntimeError):
    pass


def default_authorization(business_id: str) -> dict:
    return {
        "schema_version": SCHEMA_VERSION, "private_state": True,
        "business_id": business_id, "status": "active",
        "capabilities": {c: (c == "drafting") for c in CAPABILITIES},
        "limits": {"spend_cap": None, "currency": None, "messages_per_day": None},
        "accounts": {}, "audience": None, "content_policy": None,
        "granted_by": None, "granted_at": None, "expires_at": None, "revoked_at": None,
    }


def _auth_path(business_id: str, root: Optional[Path]) -> Path:
    return business_dir(business_id, root) / "authorization.json"


def _runs_path(business_id: str, root: Optional[Path]) -> Path:
    return business_dir(business_id, root) / "runs.json"


def load_authorization(business_id: str, root: Optional[Path] = None) -> dict:
    load_business(business_id, root)
    return read_json(_auth_path(business_id, root)) or default_authorization(business_id)


def audit(business_id: str, event: str, detail: dict, *, actor: str = "open-gtm",
          root: Optional[Path] = None, now: Optional[datetime] = None) -> dict:
    """Append one line to the audit log. Never pass secrets in ``detail``."""
    entry = {"at": now_iso(now), "actor": actor, "event": event, "detail": detail}
    path = business_dir(business_id, root) / "audit.log.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return entry


def read_audit(business_id: str, root: Optional[Path] = None) -> List[dict]:
    path = business_dir(business_id, root) / "audit.log.jsonl"
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def grant(business_id: str, capabilities: List[str], *, granted_by: str,
          spend_cap=None, currency: Optional[str] = None,
          messages_per_day: Optional[int] = None, expires_at: Optional[str] = None,
          accounts: Optional[dict] = None, audience: Optional[str] = None,
          content_policy: Optional[str] = None, root: Optional[Path] = None,
          now: Optional[datetime] = None) -> dict:
    """Save an execution scope the user stated explicitly."""
    unknown = [c for c in capabilities if c not in CAPABILITIES]
    if unknown:
        raise ValueError(f"unknown capabilities: {unknown}; choose from {CAPABILITIES}")
    if not granted_by or not granted_by.strip():
        raise ValueError("a grant must record who granted it")
    if any(c in SPEND_CAPABILITIES for c in capabilities):
        if spend_cap is None or currency is None:
            raise ValueError("spend capabilities need an explicit --spend-cap and --currency")
    if "messages" in capabilities:
        if not messages_per_day or messages_per_day < 1:
            raise ValueError("the messages capability needs a --messages-per-day limit")
        if not audience or not content_policy:
            raise ValueError("the messages capability needs --audience and --content-policy")
    if expires_at:
        parse_iso(expires_at)
    auth = load_authorization(business_id, root)
    auth["status"] = "active"
    auth["revoked_at"] = None
    for cap in capabilities:
        auth["capabilities"][cap] = True
    auth["capabilities"]["drafting"] = True
    if spend_cap is not None:
        auth["limits"]["spend_cap"] = float(Decimal(str(spend_cap)))
        auth["limits"]["currency"] = normalize_currency(currency)
    if messages_per_day is not None:
        auth["limits"]["messages_per_day"] = int(messages_per_day)
    auth["accounts"].update(accounts or {})
    auth["audience"] = audience or auth.get("audience")
    auth["content_policy"] = content_policy or auth.get("content_policy")
    auth["granted_by"] = granted_by
    auth["granted_at"] = now_iso(now)
    auth["expires_at"] = expires_at
    write_json_atomic(_auth_path(business_id, root), auth)
    audit(business_id, "authorization_granted",
          {"capabilities": sorted(capabilities), "limits": auth["limits"],
           "expires_at": expires_at}, actor=granted_by, root=root, now=now)
    return auth


def revoke(business_id: str, *, revoked_by: str, root: Optional[Path] = None,
           now: Optional[datetime] = None) -> dict:
    """Stop all external actions. Drafts, evidence, and history are untouched."""
    auth = load_authorization(business_id, root)
    auth["status"] = "revoked"
    auth["revoked_at"] = now_iso(now)
    for cap in EXTERNAL_CAPABILITIES:
        auth["capabilities"][cap] = False
    write_json_atomic(_auth_path(business_id, root), auth)
    audit(business_id, "authorization_revoked", {}, actor=revoked_by, root=root, now=now)
    return auth


@contextmanager
def run_lock(business_id: str, name: str = "run", root: Optional[Path] = None,
             stale_seconds: int = LOCK_STALE_SECONDS) -> Iterator[Path]:
    """Exclusive lock so two runs for one business never overlap."""
    path = business_dir(business_id, root) / f".{name}.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and time.time() - path.stat().st_mtime > stale_seconds:
        path.unlink()
    try:
        fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise LockHeld(f"another run holds {path.name}; try again later") from exc
    try:
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        yield path
    finally:
        if path.exists():
            path.unlink()


def _load_runs(business_id: str, root: Optional[Path]) -> dict:
    return read_json(_runs_path(business_id, root)) or {
        "schema_version": SCHEMA_VERSION, "private_state": True,
        "business_id": business_id, "runs": {}, "spent": {}, "paused": []}


def spend_status(business_id: str, root: Optional[Path] = None) -> dict:
    auth = load_authorization(business_id, root)
    runs = _load_runs(business_id, root)
    cur = auth["limits"]["currency"]
    return {"currency": cur, "cap": auth["limits"]["spend_cap"],
            "spent": runs["spent"].get(cur, 0.0) if cur else None}


def _result(status: str, reason: str, **extra) -> dict:
    out = {"schema_version": SCHEMA_VERSION, "status": status, "reason": reason}
    out.update(extra)
    return out


def execute_action(business_id: str, action: dict, *, adapter: Optional[ActionAdapter] = None,
                   dry_run: bool = False, max_attempts: int = DEFAULT_MAX_ATTEMPTS,
                   root: Optional[Path] = None, now: Optional[datetime] = None) -> dict:
    """Run one action under the saved authorization.

    ``action``: {"key": idempotency key, "capability": one of CAPABILITIES,
    "summary": short text, "payload": dict, optional "amount" and "currency"}.

    Statuses: drafted, executed, dry_run, duplicate_skipped, needs_review_in_flight,
    blocked_unauthorized, blocked_revoked, blocked_expired, blocked_currency_mismatch,
    paused_spend_cap, paused_volume_cap, retry_limit_reached, not_configured, failed.
    """
    key = action.get("key")
    capability = action.get("capability")
    if not key or not isinstance(key, str):
        raise ValueError("an action needs a string idempotency 'key'")
    if capability not in CAPABILITIES:
        raise ValueError(f"unknown capability {capability!r}")
    moment = now or datetime.now(timezone.utc)
    business = load_business(business_id, root)
    summary = action.get("summary", "")

    def log(status: str, reason: str, **extra) -> dict:
        audit(business_id, "action", {"key": key, "capability": capability,
                                      "summary": summary, "status": status,
                                      "reason": reason, "dry_run": dry_run},
              root=root, now=moment)
        return _result(status, reason, key=key, capability=capability, **extra)

    with run_lock(business_id, "actions", root):
        runs = _load_runs(business_id, root)
        prior = runs["runs"].get(key)

        # 1. Idempotency: a completed or in-flight action is never repeated.
        if prior and prior["status"] == "executed":
            return log("duplicate_skipped", "this action already completed; not repeated",
                       first_executed_at=prior.get("finished_at"))
        if prior and prior["status"] == "in_flight":
            return log("needs_review_in_flight",
                       "a previous attempt started and its outcome is unknown; "
                       "check the external system before retrying")

        # 2. Drafting is always allowed and never external.
        if capability == "drafting":
            if not dry_run:
                runs["runs"][key] = {"status": "executed", "capability": capability,
                                     "summary": summary, "finished_at": now_iso(moment),
                                     "attempts": 1, "external": False}
                write_json_atomic(_runs_path(business_id, root), runs)
            return log("dry_run" if dry_run else "drafted", "draft recorded; nothing external")

        # 3. Scope.
        auth = load_authorization(business_id, root)
        if auth["status"] == "revoked":
            return log("blocked_revoked", "execution authority was revoked; drafts remain available")
        if auth.get("expires_at") and parse_iso(auth["expires_at"]) <= moment:
            return log("blocked_expired", "authorization expired; ask the owner to renew it")
        if not auth["capabilities"].get(capability):
            return log("blocked_unauthorized",
                       f"'{capability}' is outside the saved authorization (draft-only by default)")

        # 4. Spend cap.
        amount = action.get("amount")
        spend = None
        if capability in SPEND_CAPABILITIES and amount is None:
            return log("blocked_unauthorized", "a spend action must state its amount and currency")
        if amount is not None:
            cap, cap_cur = auth["limits"]["spend_cap"], auth["limits"]["currency"]
            if cap is None or cap_cur is None:
                return log("blocked_unauthorized", "no spend cap is set, so no spend is allowed")
            spend = Money.of(amount, action.get("currency") or "")
            if spend.currency != cap_cur:
                return log("blocked_currency_mismatch",
                           f"action is in {spend.currency} but the cap is in {cap_cur}; "
                           "no conversion without a stated rate")
            already = Money.of(runs["spent"].get(cap_cur, 0), cap_cur)
            if (already + spend) > Money.of(cap, cap_cur):
                pause = {"key": key, "at": now_iso(moment), "reason": "spend_cap",
                         "cap": cap, "spent": float(already.amount),
                         "requested": float(spend.amount), "currency": cap_cur}
                if not dry_run:
                    runs["paused"].append(pause)
                    write_json_atomic(_runs_path(business_id, root), runs)
                return log("paused_spend_cap",
                           f"would exceed the {cap_cur} {cap:.2f} cap "
                           f"({already.amount} spent, {spend.amount} requested)", pause=pause)

        # 5. Volume cap (messages per local day).
        if capability == "messages":
            limit = auth["limits"].get("messages_per_day")
            tz_name = business.get("timezone") or "UTC"
            today = local_date(moment, tz_name)
            sent_today = sum(
                1 for r in runs["runs"].values()
                if r.get("capability") == "messages" and r["status"] == "executed"
                and local_date(parse_iso(r["finished_at"]), tz_name) == today)
            if limit is None or sent_today >= limit:
                return log("paused_volume_cap",
                           f"daily message limit reached ({sent_today}/{limit}) for {today} ({tz_name})")

        # 6. Retry limit.
        attempts = prior["attempts"] if prior else 0
        if attempts >= max_attempts:
            return log("retry_limit_reached", f"{attempts} failed attempts; not retrying automatically")

        # 7. Dry run stops before anything external.
        if dry_run:
            return log("dry_run", "authorized; nothing was executed because this is a dry run")

        # 8. Connector.
        adapter = adapter or get_action_adapter(capability)
        if adapter is None:
            return log("not_configured",
                       f"no connector is configured for '{capability}'. "
                       + MANUAL_HINTS.get(capability, ""))

        # 9. Mark in-flight BEFORE calling out, so a crash cannot cause a resend.
        runs["runs"][key] = {"status": "in_flight", "capability": capability,
                             "summary": summary, "started_at": now_iso(moment),
                             "attempts": attempts + 1, "external": True,
                             "adapter": getattr(adapter, "name", type(adapter).__name__)}
        write_json_atomic(_runs_path(business_id, root), runs)
        try:
            receipt = adapter.execute(key, action)
        except Exception as exc:  # the adapter reports a definite failure by raising
            runs["runs"][key]["status"] = "failed"
            runs["runs"][key]["last_error"] = type(exc).__name__
            write_json_atomic(_runs_path(business_id, root), runs)
            return log("failed", f"connector error ({type(exc).__name__}); nothing recorded as done",
                       attempts=attempts + 1)
        runs["runs"][key].update({"status": "executed", "finished_at": now_iso(moment),
                                  "receipt": receipt})
        if spend is not None:
            runs["spent"][spend.currency] = float(
                (Money.of(runs["spent"].get(spend.currency, 0), spend.currency) + spend).amount)
        write_json_atomic(_runs_path(business_id, root), runs)
        return log("executed", "completed by the connector", receipt=receipt)
