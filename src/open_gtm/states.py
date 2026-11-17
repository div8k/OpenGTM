"""Pipeline state machines for creators and sales.

Every transition records actor, timestamp, evidence, and next task. Some states
require a specific kind of evidence: a draft is never proof of contact.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, FrozenSet, Optional

from .util import now_iso

EVIDENCE_KINDS = frozenset({
    "observation", "draft", "sent_message", "connector_receipt", "user_confirmed",
    "signed_agreement", "payment_confirmed", "delivery_received", "published_link",
    "metrics_export",
})

_SENT = frozenset({"sent_message", "connector_receipt", "user_confirmed"})


class TransitionError(ValueError):
    pass


@dataclass(frozen=True)
class Pipeline:
    name: str
    transitions: Dict[str, FrozenSet[str]]
    initial: str
    side_exits: FrozenSet[str] = frozenset()      # reachable from any active state
    terminal: FrozenSet[str] = frozenset()
    evidence_required: Dict[str, FrozenSet[str]] = field(default_factory=dict)

    @property
    def states(self) -> FrozenSet[str]:
        out = set(self.transitions) | set(self.side_exits) | set(self.terminal)
        for targets in self.transitions.values():
            out |= set(targets)
        return frozenset(out)

    def allowed(self, current: str, paused_from: Optional[str] = None) -> FrozenSet[str]:
        if current == "paused":
            return frozenset({paused_from} if paused_from else set()) | (self.side_exits - {"paused"})
        if current in self.terminal:
            return self.transitions.get(current, frozenset())
        return self.transitions.get(current, frozenset()) | self.side_exits


def _fs(*items: str) -> FrozenSet[str]:
    return frozenset(items)


CREATOR_PIPELINE = Pipeline(
    name="creator",
    initial="discovered",
    transitions={
        "discovered": _fs("screened"),
        "screened": _fs("shortlisted"),
        "shortlisted": _fs("outreach_draft"),
        "outreach_draft": _fs("contacted"),
        "contacted": _fs("replied"),
        "replied": _fs("terms_proposed"),
        "terms_proposed": _fs("approved"),
        "approved": _fs("contracted"),
        "contracted": _fs("production"),
        "production": _fs("delivered"),
        "delivered": _fs("revisions", "accepted"),
        "revisions": _fs("delivered"),
        "accepted": _fs("published", "measured"),
        "published": _fs("measured"),
        "measured": _fs("renewal", "archive"),
        "renewal": _fs("terms_proposed", "archive"),
        "declined": _fs("archive"),
        "withdrawn": _fs("archive"),
    },
    side_exits=_fs("declined", "paused", "withdrawn"),
    terminal=_fs("declined", "withdrawn", "archive"),
    evidence_required={
        "contacted": _SENT,
        "replied": _fs("observation", "user_confirmed", "connector_receipt"),
        "contracted": _fs("signed_agreement", "user_confirmed"),
        "delivered": _fs("delivery_received", "user_confirmed"),
        "published": _fs("published_link", "user_confirmed"),
        "measured": _fs("metrics_export", "user_confirmed", "observation"),
    },
)

SALES_PIPELINE = Pipeline(
    name="sales",
    initial="researched",
    transitions={
        "researched": _fs("qualified"),
        "qualified": _fs("outreach_draft"),
        "outreach_draft": _fs("contacted"),
        "contacted": _fs("replied"),
        "replied": _fs("meeting"),
        "meeting": _fs("opportunity"),
        "opportunity": _fs("proposal"),
        "proposal": _fs("won"),
        "nurture": _fs("qualified"),
    },
    side_exits=_fs("lost", "nurture", "paused"),
    terminal=_fs("won", "lost"),
    evidence_required={
        "contacted": _SENT,
        "replied": _fs("observation", "user_confirmed", "connector_receipt"),
        "won": _fs("signed_agreement", "payment_confirmed", "user_confirmed"),
    },
)

PIPELINES = {"creator": CREATOR_PIPELINE, "sales": SALES_PIPELINE}


def new_record(pipeline: Pipeline, record_id: str, actor: str, evidence: str,
               now: Optional[datetime] = None, **extra) -> dict:
    ts = now_iso(now)
    rec = {"id": record_id, "pipeline": pipeline.name, "state": pipeline.initial,
           "paused_from": None, "next_task": None,
           "history": [{"from": None, "to": pipeline.initial, "actor": actor, "at": ts,
                        "evidence_kind": "observation", "evidence": evidence,
                        "next_task": None}]}
    rec.update(extra)
    return rec


def transition(pipeline: Pipeline, record: dict, to: str, *, actor: str, evidence: str,
               evidence_kind: str, next_task: Optional[str] = None,
               now: Optional[datetime] = None) -> dict:
    """Apply a transition in place and return the record. Raises TransitionError
    when the move is not allowed or its evidence is insufficient."""
    current = record["state"]
    if not actor or not str(actor).strip():
        raise TransitionError("a transition needs an actor")
    if not evidence or not str(evidence).strip():
        raise TransitionError("a transition needs evidence")
    if evidence_kind not in EVIDENCE_KINDS:
        raise TransitionError(f"unknown evidence kind {evidence_kind!r}")
    if to not in pipeline.states:
        raise TransitionError(f"unknown state {to!r} for {pipeline.name} pipeline")
    allowed = pipeline.allowed(current, record.get("paused_from"))
    if to not in allowed:
        raise TransitionError(
            f"cannot move from {current!r} to {to!r}; allowed: {sorted(allowed)}")
    required = pipeline.evidence_required.get(to)
    if required and evidence_kind not in required:
        raise TransitionError(
            f"state {to!r} needs evidence of kind {sorted(required)}, got {evidence_kind!r}"
            + (" (a draft is not proof that something was sent)" if evidence_kind == "draft" else ""))
    record["paused_from"] = current if to == "paused" else None
    record["state"] = to
    record["next_task"] = next_task
    record.setdefault("history", []).append({
        "from": current, "to": to, "actor": actor, "at": now_iso(now),
        "evidence_kind": evidence_kind, "evidence": evidence, "next_task": next_task})
    return record
