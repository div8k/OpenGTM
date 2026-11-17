"""Creator import and explainable ranking.

Key rules implemented here:
- Creator location and audience geography are independent pieces of evidence.
- Hard gates run before scoring; an unknown gate is never a pass.
- Missing evidence widens a score range instead of being renormalized away.
- Typical reach is the median of a recent sample, never the single best clip.
- Unknown paid-usage rights mean "not ready for paid amplification".
"""
from __future__ import annotations

import csv
import io
from datetime import date
from pathlib import Path
from statistics import median
from typing import Dict, List, Optional

from . import SCHEMA_VERSION
from .money import normalize_currency, parse_date
from .util import split_multi, tri_state

DIMENSIONS = ("niche", "portfolio", "logistics", "audience", "performance", "budget_rights")
DIMENSION_LABELS = {
    "niche": "Niche and product understanding",
    "portfolio": "Portfolio / creative fit",
    "logistics": "Production logistics / local filming fit",
    "audience": "Audience relevance and target geography",
    "performance": "Relevant performance / reliability evidence",
    "budget_rights": "Budget and rights fit",
}
# Product decisions, configurable per campaign. Not empirical laws.
DEFAULT_WEIGHTS = {
    "asset_production": {"niche": 25, "portfolio": 25, "logistics": 20, "audience": 0,
                         "performance": 10, "budget_rights": 20},
    "audience_distribution": {"niche": 20, "portfolio": 15, "logistics": 5, "audience": 30,
                              "performance": 15, "budget_rights": 15},
}
OBJECTIVES = ("asset_production", "audience_distribution", "hybrid")
OUTLIER_FACTOR = 5
CONFIDENT_COVERAGE = 0.8

CSV_COLUMNS = [
    "id", "name", "handles", "profile_urls", "public_business_contact_source", "niche",
    "formats", "creator_location", "creator_location_source", "location_claims",
    "audience_geography", "audience_data_source", "languages_evidenced", "portfolio_urls",
    "sampled_content_count", "recent_views", "metrics_observed_at", "sponsored_examples",
    "rate", "currency", "rate_date", "rights_organic", "rights_paid", "travel_ok",
    "remote_only", "available_by", "conflicts", "rating_niche", "rating_portfolio",
    "rating_logistics", "rating_audience", "rating_performance", "rating_budget_rights",
    "risks", "missing_information", "next_step",
]


class CreatorImportError(ValueError):
    pass


def _num(value, field: str, row_id: str) -> Optional[float]:
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(str(value).replace(",", "").strip())
    except ValueError as exc:
        raise CreatorImportError(f"{row_id}: '{field}' is not a number: {value!r}") from exc


def _rating(value, field: str, row_id: str) -> Optional[float]:
    num = _num(value, field, row_id)
    if num is None:
        return None
    if not 0 <= num <= 1:
        raise CreatorImportError(f"{row_id}: '{field}' must be between 0 and 1, got {num}")
    return num


def _audience(value: Optional[str], row_id: str) -> Optional[Dict[str, float]]:
    parts = split_multi(value)
    if not parts:
        return None
    out: Dict[str, float] = {}
    for part in parts:
        if ":" not in part:
            raise CreatorImportError(
                f"{row_id}: audience_geography must be 'Place:share' pairs, got {part!r}")
        place, share = part.rsplit(":", 1)
        num = _num(share, "audience_geography", row_id)
        if num is None or not 0 <= num <= 1:
            raise CreatorImportError(f"{row_id}: audience share must be 0-1, got {share!r}")
        out[place.strip()] = num
    if sum(out.values()) > 1.0001:
        raise CreatorImportError(f"{row_id}: audience shares add up to more than 1")
    return out


def parse_row(row: dict) -> dict:
    """Turn one CSV row into a creator record. Empty cells stay None (unknown)."""
    rid = (row.get("id") or "").strip()
    if not rid:
        raise CreatorImportError("every row needs an 'id'")
    if not (row.get("name") or "").strip():
        raise CreatorImportError(f"{rid}: every row needs a 'name'")
    currency = (row.get("currency") or "").strip()
    rate = _num(row.get("rate"), "rate", rid)
    if rate is not None and not currency:
        raise CreatorImportError(f"{rid}: a rate needs a currency")
    views = [_num(v, "recent_views", rid) for v in split_multi(row.get("recent_views"))]
    return {
        "id": rid, "name": row["name"].strip(),
        "handles": split_multi(row.get("handles")),
        "profile_urls": split_multi(row.get("profile_urls")),
        "public_business_contact_source": (row.get("public_business_contact_source") or "").strip() or None,
        "niche": split_multi(row.get("niche")),
        "formats": split_multi(row.get("formats")),
        "creator_location": (row.get("creator_location") or "").strip() or None,
        "creator_location_source": (row.get("creator_location_source") or "").strip() or None,
        "location_claims": split_multi(row.get("location_claims")),
        "audience_geography": _audience(row.get("audience_geography"), rid),
        "audience_data_source": (row.get("audience_data_source") or "").strip() or None,
        "languages_evidenced": split_multi(row.get("languages_evidenced")),
        "portfolio_urls": split_multi(row.get("portfolio_urls")),
        "sampled_content_count": _num(row.get("sampled_content_count"), "sampled_content_count", rid),
        "recent_views": [v for v in views if v is not None],
        "metrics_observed_at": (row.get("metrics_observed_at") or "").strip() or None,
        "sponsored_examples": split_multi(row.get("sponsored_examples")),
        "rate": rate, "currency": normalize_currency(currency) if currency else None,
        "rate_date": (row.get("rate_date") or "").strip() or None,
        "rights_organic": tri_state(row.get("rights_organic")),
        "rights_paid": tri_state(row.get("rights_paid")),
        "travel_ok": tri_state(row.get("travel_ok")),
        "remote_only": tri_state(row.get("remote_only")),
        "available_by": (row.get("available_by") or "").strip() or None,
        "conflicts": split_multi(row.get("conflicts")),
        "ratings": {dim: _rating(row.get(f"rating_{dim}"), f"rating_{dim}", rid)
                    for dim in DIMENSIONS},
        "risks": (row.get("risks") or "").strip() or None,
        "missing_information": (row.get("missing_information") or "").strip() or None,
        "next_step": (row.get("next_step") or "").strip() or None,
    }


def import_csv(path: Path) -> List[dict]:
    with Path(path).open("r", encoding="utf-8-sig", newline="") as fh:
        return import_csv_text(fh.read())


def import_csv_text(text: str) -> List[dict]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "id" not in reader.fieldnames or "name" not in reader.fieldnames:
        raise CreatorImportError("the CSV needs at least 'id' and 'name' columns")
    creators, seen = [], set()
    for row in reader:
        if not any((v or "").strip() for v in row.values() if isinstance(v, str)):
            continue
        rec = parse_row(row)
        if rec["id"] in seen:
            raise CreatorImportError(f"duplicate creator id {rec['id']!r}")
        seen.add(rec["id"])
        creators.append(rec)
    return creators


# --------------------------------------------------------------------- campaign

def normalize_campaign(campaign: dict) -> dict:
    objective = campaign.get("objective")
    if objective not in OBJECTIVES:
        raise ValueError(f"campaign objective must be one of {OBJECTIVES}")
    out = dict(campaign)
    out.setdefault("requires_on_site", False)
    out["filming_locations"] = [s.strip() for s in campaign.get("filming_locations", [])]
    out["target_audience_geos"] = [s.strip() for s in campaign.get("target_audience_geos", [])]
    out.setdefault("needs_paid_usage", False)
    out.setdefault("needs_organic_usage", False)
    if out.get("budget_per_creator") is not None:
        if not out.get("currency"):
            raise ValueError("a campaign budget needs a currency")
        out["currency"] = normalize_currency(out["currency"])
    if out["requires_on_site"] and not out["filming_locations"]:
        raise ValueError("requires_on_site needs at least one filming location")
    weights = {}
    for obj, defaults in DEFAULT_WEIGHTS.items():
        w = dict(defaults)
        w.update((campaign.get("weights") or {}).get(obj, {}))
        unknown = set(w) - set(DIMENSIONS)
        if unknown:
            raise ValueError(f"unknown weight dimensions: {sorted(unknown)}")
        if any(v < 0 for v in w.values()) or sum(w.values()) != 100:
            raise ValueError(f"weights for {obj} must be non-negative and total 100")
        weights[obj] = w
    out["weights"] = weights
    return out


def _same_place(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


def _in_places(place: Optional[str], places: List[str]) -> bool:
    return bool(place) and any(_same_place(place, p) for p in places)


# ------------------------------------------------------------------------ gates

def evaluate_gates(creator: dict, campaign: dict) -> Dict[str, dict]:
    """Each gate is 'pass', 'fail', or 'unknown' with a plain-language reason."""
    gates: Dict[str, dict] = {}

    def put(name: str, status: str, reason: str) -> None:
        gates[name] = {"status": status, "reason": reason}

    # Location / logistics
    conflict = location_conflict(creator)
    if campaign["requires_on_site"]:
        places = campaign["filming_locations"]
        where = " or ".join(places)
        if creator["remote_only"] is True:
            put("location", "fail", f"works remote-only; this campaign films on site in {where}")
        elif conflict:
            put("location", "unknown", f"location evidence conflicts ({conflict}); confirm before relying on it")
        elif _in_places(creator["creator_location"], places):
            put("location", "pass", f"based in {creator['creator_location']} "
                f"(evidence: {creator['creator_location_source'] or 'not recorded'})")
        elif creator["travel_ok"] is True:
            put("location", "pass", f"not based in {where} but has confirmed they can travel")
        elif creator["creator_location"] and creator["travel_ok"] is False:
            put("location", "fail", f"based in {creator['creator_location']} and cannot travel to {where}")
        else:
            put("location", "unknown", f"cannot confirm they can film on site in {where}")
    else:
        put("location", "pass", "no on-site filming required")

    # Deadline
    deadline = parse_date(campaign.get("deadline"))
    available = parse_date(creator.get("available_by"))
    if deadline is None:
        put("deadline", "pass", "no deadline set")
    elif available is None:
        put("deadline", "unknown", f"availability before {deadline.isoformat()} not confirmed")
    elif available > deadline:
        put("deadline", "fail", f"earliest delivery {available.isoformat()} is after the "
            f"{deadline.isoformat()} deadline")
    else:
        put("deadline", "pass", f"can deliver by {available.isoformat()}")

    # Rights
    needed = [("paid", "rights_paid", campaign["needs_paid_usage"]),
              ("organic", "rights_organic", campaign["needs_organic_usage"])]
    failed = [n for n, f, need in needed if need and creator[f] is False]
    unknown = [n for n, f, need in needed if need and creator[f] is None]
    if failed:
        put("rights", "fail", f"required {' and '.join(failed)} usage rights are not available")
    elif unknown:
        put("rights", "unknown", f"{' and '.join(unknown)} usage rights not confirmed")
    else:
        put("rights", "pass", "required usage rights confirmed or not needed")

    # Conflicts
    if creator["conflicts"]:
        put("conflicts", "fail", "explicit conflict: " + "; ".join(creator["conflicts"]))
    else:
        put("conflicts", "pass", "no explicit conflict recorded")

    # Budget
    budget = campaign.get("budget_per_creator")
    if budget is None:
        put("budget", "pass", "no per-creator budget set")
    elif creator["rate"] is None:
        put("budget", "unknown", "rate unknown; ask for a quote")
    elif creator["currency"] != campaign["currency"]:
        put("budget", "unknown", f"rate is in {creator['currency']} but the budget is in "
            f"{campaign['currency']}; not compared without a stated exchange rate")
    elif creator["rate"] > budget:
        put("budget", "fail", f"rate {creator['currency']} {creator['rate']:.0f} exceeds the "
            f"{campaign['currency']} {budget:.0f} per-creator budget")
    else:
        put("budget", "pass", f"rate {creator['currency']} {creator['rate']:.0f} is within budget "
            "(check what the rate includes)")
    return gates


def location_conflict(creator: dict) -> Optional[str]:
    """Report disagreeing location claims instead of silently choosing one."""
    base = creator.get("creator_location")
    others = [c for c in creator.get("location_claims", []) if not base or not _same_place(c, base)]
    if base and others:
        return f"'{base}' vs '{', '.join(others)}'"
    if not base and len({c.casefold() for c in others}) > 1:
        return " vs ".join(f"'{c}'" for c in others)
    return None


# ---------------------------------------------------------------------- scoring

def reach_summary(creator: dict) -> dict:
    views = creator.get("recent_views") or []
    if not views:
        return {"typical_views": None, "sample_size": 0, "outlier": False, "max_views": None}
    typical = median(views)
    top = max(views)
    outlier = len(views) >= 3 and typical > 0 and top >= OUTLIER_FACTOR * typical
    return {"typical_views": typical, "sample_size": len(views), "outlier": outlier,
            "max_views": top}


def effective_ratings(creator: dict, campaign: dict) -> Dict[str, dict]:
    """Ratings actually used, each with the reason. Evidence-free ratings are dropped."""
    out: Dict[str, dict] = {}
    for dim in DIMENSIONS:
        out[dim] = {"value": creator["ratings"].get(dim), "basis": "rater-supplied"
                    if creator["ratings"].get(dim) is not None else "no evidence"}

    # Audience: needs a data source. A guess is not evidence.
    geos = campaign["target_audience_geos"]
    if not creator.get("audience_data_source"):
        if out["audience"]["value"] is not None:
            out["audience"] = {"value": None, "basis": "rating ignored: no audience data source recorded"}
        else:
            out["audience"] = {"value": None, "basis": "audience geography unknown; request a media kit "
                               "or analytics export"}
    elif out["audience"]["value"] is None and creator.get("audience_geography") and geos:
        share = sum(v for place, v in creator["audience_geography"].items() if _in_places(place, geos))
        out["audience"] = {"value": round(min(share, 1.0), 4),
                           "basis": f"{share:.0%} of audience in target area per {creator['audience_data_source']}"}

    # Performance: derived from the MEDIAN of recent views when a reference is given.
    reach = reach_summary(creator)
    ref = campaign.get("views_reference")
    if out["performance"]["value"] is None and ref and reach["typical_views"] is not None:
        out["performance"] = {"value": round(min(reach["typical_views"] / ref, 1.0), 4),
                              "basis": f"median of {reach['sample_size']} recent posts "
                                       f"({reach['typical_views']:.0f} views) vs reference {ref:.0f}"}
    return out


def score(ratings: Dict[str, dict], weights: Dict[str, int]) -> dict:
    """Fit range and evidence coverage. Unknowns count 0 at the low end and full
    marks at the high end; weights are never renormalized."""
    low = sum(weights[d] * ratings[d]["value"] for d in DIMENSIONS if ratings[d]["value"] is not None)
    unknown_weight = sum(weights[d] for d in DIMENSIONS if ratings[d]["value"] is None)
    total = sum(weights.values())
    missing = [DIMENSION_LABELS[d] for d in DIMENSIONS if ratings[d]["value"] is None and weights[d] > 0]
    return {"low": int(round(low)), "high": int(round(low + unknown_weight)),
            "evidence_coverage": round((total - unknown_weight) / total, 2) if total else 0.0,
            "missing_evidence": missing}


def _explain(creator: dict, campaign: dict, result: dict) -> str:
    parts = []
    primary = result["primary_objective"]
    fit = result["fits"][primary]
    rng = f"{fit['low']}" if fit["low"] == fit["high"] else f"{fit['low']}-{fit['high']}"
    label = primary.replace("_", " ")
    parts.append(f"{creator['name']}: {label} fit {rng} of 100 with "
                 f"{fit['evidence_coverage']:.0%} of the weighting backed by evidence.")
    fails = [g["reason"] for g in result["gates"].values() if g["status"] == "fail"]
    unknowns = [g["reason"] for g in result["gates"].values() if g["status"] == "unknown"]
    if fails:
        parts.append("Not eligible: " + "; ".join(fails) + ".")
    if unknowns:
        parts.append("Unverified: " + "; ".join(unknowns) + ".")
    if fit["missing_evidence"]:
        parts.append("No evidence yet for: " + ", ".join(fit["missing_evidence"]) + ".")
    prod, dist = result["fits"]["asset_production"], result["fits"]["audience_distribution"]
    if prod["low"] - dist["high"] >= 15:
        parts.append("Stronger as a producer of assets than as a route to your audience.")
    elif dist["low"] - prod["high"] >= 15:
        parts.append("Stronger for reaching your audience than for producing assets.")
    if result["reach"]["outlier"]:
        parts.append(f"One clip reached {result['reach']['max_views']:.0f} views but the typical "
                     f"recent post gets about {result['reach']['typical_views']:.0f}; ranked on the typical figure.")
    if result["flags"].get("location_conflict"):
        parts.append(f"Location claims disagree ({result['flags']['location_conflict']}); both are shown, neither assumed.")
    if not result["paid_amplification_ready"]:
        parts.append("Not ready for paid amplification: paid-usage rights are "
                     + ("unavailable." if creator["rights_paid"] is False else "unconfirmed."))
    return " ".join(parts)


def rank(creators: List[dict], campaign: dict) -> dict:
    """Rank creators for a campaign. Returns a machine-readable report."""
    campaign = normalize_campaign(campaign)
    objective = campaign["objective"]
    primary = "asset_production" if objective == "asset_production" else "audience_distribution"
    results = []
    for creator in creators:
        gates = evaluate_gates(creator, campaign)
        ratings = effective_ratings(creator, campaign)
        fits = {obj: score(ratings, campaign["weights"][obj]) for obj in DEFAULT_WEIGHTS}
        statuses = {g["status"] for g in gates.values()}
        status = "gated_out" if "fail" in statuses else "provisional" if "unknown" in statuses else "eligible"
        if objective == "hybrid":
            key_low = (fits["asset_production"]["low"] + fits["audience_distribution"]["low"]) / 2
            key_high = (fits["asset_production"]["high"] + fits["audience_distribution"]["high"]) / 2
            coverage = min(f["evidence_coverage"] for f in fits.values())
        else:
            key_low, key_high = fits[primary]["low"], fits[primary]["high"]
            coverage = fits[primary]["evidence_coverage"]
        result = {
            "id": creator["id"], "name": creator["name"], "status": status,
            "primary_objective": primary, "gates": gates, "ratings": ratings, "fits": fits,
            "rank_low": key_low, "rank_high": key_high, "evidence_coverage": coverage,
            "reach": reach_summary(creator),
            "creator_location": creator["creator_location"],
            "creator_location_source": creator["creator_location_source"],
            "audience_geography": creator["audience_geography"],
            "audience_data_source": creator["audience_data_source"],
            "paid_amplification_ready": creator["rights_paid"] is True,
            "flags": {"location_conflict": location_conflict(creator)},
            "profile_urls": creator["profile_urls"],
        }
        result["explanation"] = _explain(creator, campaign, result)
        results.append(result)

    order = {"eligible": 0, "provisional": 1, "gated_out": 2}
    results.sort(key=lambda r: (order[r["status"]], -r["rank_low"], -r["rank_high"], r["id"]))
    ranked = [r for r in results if r["status"] != "gated_out"]
    confident = None
    if ranked:
        top = ranked[0]
        rivals_high = max((r["rank_high"] for r in ranked[1:]), default=-1)
        if (top["status"] == "eligible" and top["evidence_coverage"] >= CONFIDENT_COVERAGE
                and top["rank_low"] > rivals_high):
            confident = top["id"]
    if confident:
        summary = f"Top match: {confident}."
    elif ranked:
        summary = ("No confident top match: evidence is incomplete or score ranges overlap. "
                   "Resolve the unknowns listed for each creator before choosing.")
    else:
        summary = "No creator passed the hard gates. Widen the search or revisit the constraints."
    return {"schema_version": SCHEMA_VERSION, "campaign_id": campaign.get("id"),
            "objective": objective, "weights": campaign["weights"],
            "confident_top_match": confident, "summary": summary,
            "counts": {s: sum(1 for r in results if r["status"] == s) for s in order},
            "results": results}


def results_to_csv(report: dict) -> str:
    buf = io.StringIO()
    cols = ["id", "name", "status", "production_low", "production_high", "production_coverage",
            "distribution_low", "distribution_high", "distribution_coverage", "typical_views",
            "views_sample_size", "views_outlier", "paid_amplification_ready",
            "location_conflict", "failed_gates", "unknown_gates", "explanation"]
    writer = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    writer.writeheader()
    for r in report["results"]:
        p, d = r["fits"]["asset_production"], r["fits"]["audience_distribution"]
        writer.writerow({
            "id": r["id"], "name": r["name"], "status": r["status"],
            "production_low": p["low"], "production_high": p["high"],
            "production_coverage": p["evidence_coverage"],
            "distribution_low": d["low"], "distribution_high": d["high"],
            "distribution_coverage": d["evidence_coverage"],
            "typical_views": "" if r["reach"]["typical_views"] is None else r["reach"]["typical_views"],
            "views_sample_size": r["reach"]["sample_size"], "views_outlier": r["reach"]["outlier"],
            "paid_amplification_ready": r["paid_amplification_ready"],
            "location_conflict": r["flags"]["location_conflict"] or "",
            "failed_gates": "; ".join(k for k, g in r["gates"].items() if g["status"] == "fail"),
            "unknown_gates": "; ".join(k for k, g in r["gates"].items() if g["status"] == "unknown"),
            "explanation": r["explanation"]})
    return buf.getvalue()
