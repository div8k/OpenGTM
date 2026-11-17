"""Campaigns, tasks, experiments, the daily queue, and periodic reviews."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

from . import SCHEMA_VERSION
from .auth import load_authorization, spend_status
from .creators import OBJECTIVES, normalize_campaign
from .money import Money, convert, days_until, local_date, normalize_currency, parse_date, tz, week_bounds
from .store import load_business, load_collection, save_business, save_collection
from .util import now_iso, parse_iso, slugify

FOLLOW_UP_AFTER_DAYS = 4


# -------------------------------------------------------------------- campaigns

def create_campaign(business_id: str, spec: dict, root: Optional[Path] = None,
                    now: Optional[datetime] = None) -> dict:
    """Create a campaign record. Requires a goal; budgets need a currency."""
    business = load_business(business_id, root)
    name = (spec.get("name") or "").strip()
    goal = (spec.get("goal") or "").strip()
    if not name or not goal:
        raise ValueError("a campaign needs a name and a goal (one business outcome)")
    campaign = dict(spec)
    campaign["id"] = spec.get("id") or slugify(name)
    if not campaign.get("currency") and business.get("currency"):
        campaign["currency"] = business["currency"]
    if campaign.get("objective") is not None:
        if campaign["objective"] not in OBJECTIVES:
            raise ValueError(f"objective must be one of {OBJECTIVES}")
        campaign = normalize_campaign(campaign)
    currency = campaign.get("currency") or business.get("currency")
    for key in ("budget_total", "budget_per_creator"):
        if campaign.get(key) is not None:
            if not currency:
                raise ValueError(f"'{key}' needs a currency (none on the campaign or business)")
            if campaign[key] < 0:
                raise ValueError(f"'{key}' cannot be negative")
    campaign["currency"] = normalize_currency(currency) if currency else None
    campaign["timezone"] = campaign.get("timezone") or business.get("timezone")
    if campaign["timezone"]:
        tz(campaign["timezone"])
    for key in ("start", "end", "deadline"):
        if campaign.get(key):
            parse_date(campaign[key])
    if campaign.get("start") and campaign.get("end") and campaign["end"] < campaign["start"]:
        raise ValueError("campaign end is before its start")
    campaign.setdefault("status", "planned")
    campaign["created_at"] = now_iso(now)
    coll = load_collection(business_id, "campaigns", root)
    if campaign["id"] in coll["items"]:
        raise ValueError(f"campaign {campaign['id']!r} already exists")
    coll["items"][campaign["id"]] = campaign
    save_collection(business_id, "campaigns", coll, root)
    return campaign


def switch_currency(business_id: str, new_currency: str, *, rate, rate_date: str,
                    root: Optional[Path] = None, now: Optional[datetime] = None) -> dict:
    """Change the business currency. Planned budgets are converted with the stated
    rate; the originals are kept. Past spend records are never rewritten."""
    business = load_business(business_id, root)
    old = business.get("currency")
    new_currency = normalize_currency(new_currency)
    if not old:
        raise ValueError("the business has no currency to convert from; set one instead")
    if old == new_currency:
        return business
    coll = load_collection(business_id, "campaigns", root)
    for campaign in coll["items"].values():
        if campaign.get("currency") != old or campaign.get("status") in ("finished", "cancelled"):
            continue
        conversions = campaign.setdefault("currency_conversions", [])
        for key in ("budget_total", "budget_per_creator"):
            if campaign.get(key) is not None:
                converted, record = convert(Money.of(campaign[key], old), new_currency, rate, rate_date)
                record["field"] = key
                conversions.append(record)
                campaign[key] = float(converted.amount)
        campaign["currency"] = new_currency
    save_collection(business_id, "campaigns", coll, root)
    business["history"].append({"at": now_iso(now), "change": "currency", "from": old,
                                "to": new_currency, "rate": float(rate), "rate_date": rate_date})
    business["currency"] = new_currency
    save_business(business, root, now)
    return business


def switch_timezone(business_id: str, new_timezone: str, root: Optional[Path] = None,
                    now: Optional[datetime] = None) -> dict:
    """Change the business timezone. Due dates are calendar dates and keep their
    meaning; 'today', 'overdue', and week boundaries are recomputed in the new zone."""
    tz(new_timezone)
    business = load_business(business_id, root)
    business["history"].append({"at": now_iso(now), "change": "timezone",
                                "from": business.get("timezone"), "to": new_timezone})
    business["timezone"] = new_timezone
    save_business(business, root, now)
    return business


# ------------------------------------------------------------------------ tasks

def add_task(business_id: str, title: str, *, due: Optional[str] = None,
             owner: str = "owner", minutes: Optional[int] = None,
             blocked_by: Optional[str] = None, root: Optional[Path] = None,
             now: Optional[datetime] = None) -> dict:
    if due:
        parse_date(due)
    coll = load_collection(business_id, "tasks", root)
    task_id = f"t{len(coll['items']) + 1:04d}"
    task = {"id": task_id, "title": title, "due": due, "owner": owner, "minutes": minutes,
            "blocked_by": blocked_by, "status": "open", "created_at": now_iso(now)}
    coll["items"][task_id] = task
    save_collection(business_id, "tasks", coll, root)
    return task


# ------------------------------------------------------------------ experiments

def assess_experiment(exp: dict) -> dict:
    """Describe what a result supports. Never claims statistical significance:
    no significance test is performed here."""
    result = exp.get("result") or {}
    observed = result.get("observations")
    minimum = exp.get("minimum_observation")
    notes: List[str] = []
    if not result:
        strength = "no_result"
        notes.append("No result recorded yet.")
    elif observed is None or minimum is None:
        strength = "directional"
        notes.append("Observation count or the predefined minimum is unknown, so the result "
                     "can only be read as directional.")
    elif observed < minimum:
        strength = "directional"
        notes.append(f"{observed} observations is below the predefined minimum of {minimum}; "
                     "treat the result as directional and plan a follow-up test.")
    else:
        strength = "meets_minimum"
        notes.append(f"{observed} observations meets the predefined minimum of {minimum}. "
                     "No significance test was run; describe this as consistent with the "
                     "hypothesis, not proven.")
    if result.get("confounders"):
        notes.append("Confounders recorded: " + "; ".join(result["confounders"]) + ".")
    if exp.get("baseline") is None and result:
        notes.append("No baseline was recorded, so there is nothing to compare against.")
    return {"id": exp.get("id"), "strength": strength, "claims_significance": False,
            "decision": result.get("decision"), "notes": notes}


def campaign_economics(*, revenue: Optional[float], orders: Optional[int],
                       variable_cost_per_order: Optional[float], marketing_costs: dict,
                       currency: str, period: Optional[str], baseline: Optional[float] = None) -> dict:
    """Contribution after variable and marketing costs. Refuses to produce ROI when
    the period or cost basis is missing."""
    currency = normalize_currency(currency)
    missing = [name for name, val in (("revenue", revenue), ("orders", orders),
                                      ("variable_cost_per_order", variable_cost_per_order),
                                      ("period", period)) if val is None]
    total_marketing = float(sum(marketing_costs.values()))
    if missing:
        return {"currency": currency, "contribution_after_marketing": None, "roi": None,
                "missing": missing,
                "note": "Cannot compute contribution or ROI without: " + ", ".join(missing) + "."}
    contribution = revenue - orders * variable_cost_per_order
    after = contribution - total_marketing
    return {"currency": currency, "period": period, "revenue": revenue,
            "contribution_before_marketing": round(contribution, 2),
            "marketing_cost": round(total_marketing, 2),
            "contribution_after_marketing": round(after, 2),
            "roi": round(after / total_marketing, 2) if total_marketing > 0 else None,
            "missing": [],
            "note": ("No baseline recorded: this shows what was earned, not what the campaign "
                     "caused." if baseline is None else "Compare against the recorded baseline.")}


# ------------------------------------------------------------------ daily queue

def _days_since(ts: str, now: datetime, tz_name: str) -> int:
    return (local_date(now, tz_name) - local_date(parse_iso(ts), tz_name)).days


def build_today(business_id: str, root: Optional[Path] = None,
                now: Optional[datetime] = None) -> dict:
    """Prioritized work queue from recorded state only. Read-only."""
    now = now or datetime.now(timezone.utc)
    business = load_business(business_id, root)
    tz_name = business.get("timezone") or "UTC"
    today = local_date(now, tz_name)
    auth = load_authorization(business_id, root)
    sections = {k: [] for k in ("replies_needed", "due", "approved_actions", "drafts_to_review",
                                "follow_ups", "anomalies", "blocked", "owner_decisions")}

    for kind, coll_name in (("creator", "creators"), ("prospect", "prospects")):
        for rec in load_collection(business_id, coll_name, root)["items"].values():
            state = rec.get("state")
            label = rec.get("name") or rec["id"]
            last = rec["history"][-1]["at"] if rec.get("history") else None
            if state == "replied":
                sections["replies_needed"].append(
                    {"kind": kind, "id": rec["id"], "text": f"{label} replied; respond",
                     "next_task": rec.get("next_task")})
            elif state == "outreach_draft":
                sections["drafts_to_review"].append(
                    {"kind": kind, "id": rec["id"],
                     "text": f"Outreach draft for {label} awaits review (not sent)"})
            elif state == "contacted" and last and _days_since(last, now, tz_name) >= FOLLOW_UP_AFTER_DAYS:
                sections["follow_ups"].append(
                    {"kind": kind, "id": rec["id"],
                     "text": f"No reply from {label} in {_days_since(last, now, tz_name)} days; "
                             "consider one follow-up"})
            elif state == "paused":
                sections["blocked"].append({"kind": kind, "id": rec["id"],
                                            "text": f"{label} is paused", "unblock": rec.get("next_task")})

    for task in load_collection(business_id, "tasks", root)["items"].values():
        if task["status"] != "open":
            continue
        if task.get("blocked_by"):
            sections["blocked"].append({"kind": "task", "id": task["id"], "text": task["title"],
                                        "unblock": task["blocked_by"]})
            continue
        due = parse_date(task.get("due"))
        if due is not None and due <= today:
            late = (today - due).days
            sections["due"].append({"kind": "task", "id": task["id"], "text": task["title"],
                                    "due": task["due"], "overdue_days": late,
                                    "minutes": task.get("minutes")})

    for exp in load_collection(business_id, "experiments", root)["items"].values():
        end = parse_date(exp.get("end"))
        if end is not None and end <= today and not exp.get("result"):
            sections["owner_decisions"].append(
                {"kind": "experiment", "id": exp["id"],
                 "text": f"Experiment '{exp.get('hypothesis', exp['id'])}' ended {exp['end']}; "
                         "record the result and decide stop / continue / change"})

    spend = spend_status(business_id, root)
    if spend["cap"] and spend["spent"] is not None and spend["spent"] >= 0.8 * spend["cap"]:
        sections["anomalies"].append(
            {"kind": "spend", "text": f"Spend is {spend['currency']} {spend['spent']:.2f} of the "
                                      f"{spend['cap']:.2f} cap"})
    if auth["status"] == "revoked":
        sections["anomalies"].append({"kind": "authorization",
                                      "text": "Execution authority is revoked; working in draft-only mode"})
    elif auth.get("expires_at") and parse_iso(auth["expires_at"]) <= now:
        sections["owner_decisions"].append({"kind": "authorization",
                                            "text": "Authorization has expired; renew it or stay draft-only?"})
    sections["due"].sort(key=lambda t: -t["overdue_days"])
    external = sorted(c for c, on in auth["capabilities"].items() if on and c != "drafting")
    return {"schema_version": SCHEMA_VERSION, "business_id": business_id,
            "date": today.isoformat(), "timezone": tz_name,
            "mode": "authorized: " + ", ".join(external) if external and auth["status"] == "active"
                    else "draft-only",
            "sections": sections, "total_items": sum(len(v) for v in sections.values())}


# ----------------------------------------------------------------------- review

def build_review(business_id: str, period: str = "weekly", root: Optional[Path] = None,
                 now: Optional[datetime] = None) -> dict:
    """Review built only from recorded results, never from projections."""
    if period not in ("weekly", "monthly"):
        raise ValueError("period must be 'weekly' or 'monthly'")
    now = now or datetime.now(timezone.utc)
    business = load_business(business_id, root)
    tz_name = business.get("timezone") or "UTC"
    if period == "weekly":
        start, end = week_bounds(now, tz_name)
    else:
        today = local_date(now, tz_name)
        start = today.replace(day=1)
        end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    experiments = []
    for exp in load_collection(business_id, "experiments", root)["items"].values():
        exp_end = parse_date(exp.get("end"))
        exp_start = parse_date(exp.get("start"))
        in_period = ((exp_end is None or exp_end >= start) and (exp_start is None or exp_start <= end))
        if in_period:
            experiments.append({"experiment": exp, "assessment": assess_experiment(exp)})
    with_results = [e for e in experiments if e["assessment"]["strength"] != "no_result"]
    unknowns = []
    if not with_results:
        unknowns.append("No experiment results are recorded for this period; a review cannot be "
                        "made from planned or projected numbers.")
    return {"schema_version": SCHEMA_VERSION, "business_id": business_id, "period": period,
            "start": start.isoformat(), "end": end.isoformat(), "timezone": tz_name,
            "experiments": experiments, "results_recorded": len(with_results),
            "unknowns": unknowns, "lessons": business.get("lessons", [])}
