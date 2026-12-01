"""Monitoring: competitor posts, problem signals, and trends on X and LinkedIn.

The toolkit never reads X or LinkedIn itself. Claude (or the user) scans with the
tools available in a session and records what it found as a *scan file*. This
module validates that file, deduplicates posts across days, scores signals, and
builds the daily digest and trend counts from recorded data only. Nothing here
posts, replies, or messages anyone.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import unquote, urlsplit

from . import SCHEMA_VERSION
from .jsonschema_lite import validate as validate_schema
from .money import local_date
from .research.urls import UnsafeURL, canonicalize
from .store import (business_dir, load_business, load_collection, save_collection)
from .util import now_iso, parse_iso, read_json, write_json_atomic

PLATFORMS = ("x", "linkedin")
SIGNAL_MAX = {"problem": 35, "buyer": 20, "intent": 15, "recency": 15, "reach": 10, "location": 5}
REPLY_BAND = 70
LOOK_BAND = 50
X_REPLY_LIMIT = 280
DIRECTIONAL_BELOW = 20

_X_HOSTS = {"x.com", "twitter.com", "mobile.twitter.com", "mobile.x.com", "fxtwitter.com",
            "api.fxtwitter.com", "vxtwitter.com", "fixupx.com", "nitter.net"}
_X_STATUS = re.compile(r"^/(?:i/web/)?(?:(?P<handle>[A-Za-z0-9_]{1,15})/)?status(?:es)?/(?P<id>\d{5,25})")
_LI_ACTIVITY = re.compile(r"(?:urn:li:activity:|activity[-:])(?P<id>\d{10,25})")
_LI_SHARE = re.compile(r"urn:li:(?:share|ugcPost):(?P<id>\d{10,25})")


class WatchError(ValueError):
    pass


# ------------------------------------------------------------------ watchlist

WATCHLIST_SCHEMA = {
    "type": "object",
    "required": ["platforms", "competitors", "topics", "problem_phrases"],
    "additionalProperties": False,
    "properties": {
        "platforms": {"type": "object", "additionalProperties": False,
                      "properties": {"x": {"type": "boolean"}, "linkedin": {"type": "boolean"}}},
        "competitors": {"type": "array", "items": {
            "type": "object", "required": ["name"], "additionalProperties": False,
            "properties": {"name": {"type": "string", "minLength": 1},
                           "website": {"type": ["string", "null"]},
                           "x_handle": {"type": ["string", "null"]},
                           "linkedin_url": {"type": ["string", "null"]},
                           "people": {"type": "array", "items": {
                               "type": "object", "required": ["name"], "additionalProperties": False,
                               "properties": {"name": {"type": "string", "minLength": 1},
                                              "role": {"type": ["string", "null"]},
                                              "url": {"type": ["string", "null"]}}}}}}},
        "topics": {"type": "array", "items": {"type": "string", "minLength": 1}},
        "problem_phrases": {"type": "array", "items": {"type": "string", "minLength": 1}},
        "buyer_types": {"type": "array", "items": {"type": "string"}},
        "regions": {"type": "array", "items": {"type": "string"}},
        "exclusions": {"type": "array", "items": {"type": "string"}},
        "proof_points": {"type": "array", "items": {"type": "string"}},
        "reply_link": {"type": ["string", "null"]},
        "scan_time": {"type": ["string", "null"], "pattern": r"^([01]\d|2[0-3]):[0-5]\d$"},
    },
}


def _watchlist_path(business_id: str, root: Optional[Path]) -> Path:
    return business_dir(business_id, root) / "watchlist.json"


def save_watchlist(business_id: str, watchlist: dict, root: Optional[Path] = None) -> dict:
    load_business(business_id, root)
    data = dict(watchlist)
    data.setdefault("platforms", {"x": True, "linkedin": True})
    for key in ("competitors", "topics", "problem_phrases"):
        data.setdefault(key, [])
    errors = validate_schema(data, WATCHLIST_SCHEMA)
    if errors:
        raise WatchError("watchlist is invalid:\n- " + "\n- ".join(errors))
    if not any(data["platforms"].get(p, True) for p in PLATFORMS):
        raise WatchError("at least one platform must be on")
    names = [c["name"].strip().casefold() for c in data["competitors"]]
    if len(names) != len(set(names)):
        raise WatchError("each competitor may appear only once")
    for comp in data["competitors"]:
        if comp.get("x_handle"):
            comp["x_handle"] = comp["x_handle"].lstrip("@")
    stored = {"schema_version": SCHEMA_VERSION, "private_state": True,
              "business_id": business_id, "updated_at": now_iso(), **data}
    write_json_atomic(_watchlist_path(business_id, root), stored)
    return stored


def load_watchlist(business_id: str, root: Optional[Path] = None) -> dict:
    load_business(business_id, root)
    data = read_json(_watchlist_path(business_id, root))
    if data is None:
        raise WatchError(f"no watchlist for {business_id!r}; run `open-gtm watch setup` "
                         "or the monitoring part of onboarding")
    return data


# ---------------------------------------------------------------- post identity

def post_key(url: str) -> Tuple[str, str]:
    """Return (key, display_url) for a post link. The same post reached through
    x.com, twitter.com, fxtwitter, or a LinkedIn feed/update or posts URL gets the
    same key, so it is never counted or surfaced twice."""
    try:
        canon = canonicalize(url)
    except (UnsafeURL, ValueError) as exc:
        raise WatchError(f"not a valid post link: {url!r}") from exc
    parts = urlsplit(canon)
    host = parts.netloc.lower()
    host = host[4:] if host.startswith("www.") else host
    if host in _X_HOSTS:
        m = _X_STATUS.match(parts.path)
        if not m:
            raise WatchError(f"X link is not a single post (needs /status/<id>): {url!r}")
        handle = m.group("handle") or "i"
        return f"x:{m.group('id')}", f"https://x.com/{handle}/status/{m.group('id')}"
    if host.endswith("linkedin.com"):
        text = unquote(parts.path + "?" + parts.query)
        m = _LI_ACTIVITY.search(text)
        if m:
            return f"li:{m.group('id')}", canon
        m = _LI_SHARE.search(text)
        if m:
            return f"li-share:{m.group('id')}", canon
        raise WatchError(f"LinkedIn link is not a single post (needs an activity or share id): {url!r}")
    raise WatchError(f"only X and LinkedIn post links are supported: {url!r}")


def platform_of(key: str) -> str:
    return "x" if key.startswith("x:") else "linkedin"


# --------------------------------------------------------------------- signals

def score_signal(breakdown: Optional[dict]) -> dict:
    """Validate a problem-signal score breakdown and return total and band."""
    if not breakdown:
        raise WatchError("a signal needs a score breakdown: " + ", ".join(
            f"{k} (0-{v})" for k, v in SIGNAL_MAX.items()))
    errors = []
    for key, maximum in SIGNAL_MAX.items():
        value = breakdown.get(key)
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not 0 <= value <= maximum:
            errors.append(f"{key} must be a number from 0 to {maximum}")
    extra = set(breakdown) - set(SIGNAL_MAX)
    if extra:
        errors.append(f"unknown score factors: {sorted(extra)}")
    if errors:
        raise WatchError("invalid score breakdown: " + "; ".join(errors))
    total = int(round(sum(breakdown[k] for k in SIGNAL_MAX)))
    band = "reply" if total >= REPLY_BAND else "look" if total >= LOOK_BAND else "below"
    return {"total": total, "band": band}


# ------------------------------------------------------------------------ scans

POST_FIELDS = ("permalink", "kind", "author", "author_description", "posted_at", "summary",
               "topics", "competitor", "post_type", "claims", "so_what", "likes", "replies",
               "shares", "views", "observed_at", "score_breakdown", "reply_draft", "problem")
POST_KINDS = ("competitor", "signal", "other")
POST_TYPES = ("launch", "feature", "pricing_or_offer", "hiring", "customer_story", "event",
              "opinion", "partnership", "other")


def _check_post(raw: dict, i: int, watchlist: dict) -> dict:
    where = f"posts[{i}]"
    unknown = set(raw) - set(POST_FIELDS) - {"platform"}
    if unknown:
        raise WatchError(f"{where}: unknown fields {sorted(unknown)}")
    if not raw.get("permalink"):
        raise WatchError(f"{where}: every post needs the permalink of the post you opened")
    key, display = post_key(raw["permalink"])
    platform = platform_of(key)
    if raw.get("platform") and raw["platform"] != platform:
        raise WatchError(f"{where}: platform says {raw['platform']!r} but the link is a {platform} post")
    kind = raw.get("kind", "other")
    if kind not in POST_KINDS:
        raise WatchError(f"{where}: kind must be one of {POST_KINDS}")
    summary = (raw.get("summary") or "").strip()
    if len(summary) < 10:
        raise WatchError(f"{where}: add a short summary in your own words")
    if len(summary) > 400:
        raise WatchError(f"{where}: summary is over 400 characters; summarize, don't copy the post")
    post = {k: raw.get(k) for k in POST_FIELDS}
    post.update(key=key, permalink=display, platform=platform, kind=kind, summary=summary,
                topics=[t for t in (raw.get("topics") or []) if t])
    for metric in ("likes", "replies", "shares", "views"):
        value = raw.get(metric)
        if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
            raise WatchError(f"{where}: {metric} must be a whole number you saw, or left out")
    if any(raw.get(m) is not None for m in ("likes", "replies", "shares", "views")) and not raw.get("observed_at"):
        raise WatchError(f"{where}: engagement numbers need observed_at (when you saw them)")
    for ts in ("posted_at", "observed_at"):
        if raw.get(ts):
            try:
                parse_iso(raw[ts])
            except ValueError as exc:
                raise WatchError(f"{where}: {ts} must be an ISO date-time") from exc
    if kind == "competitor":
        names = {c["name"].casefold(): c["name"] for c in watchlist.get("competitors", [])}
        if not raw.get("competitor") or raw["competitor"].casefold() not in names:
            raise WatchError(f"{where}: competitor posts must name a competitor from the watchlist "
                             f"({', '.join(sorted(c['name'] for c in watchlist.get('competitors', []))) or 'none listed'})")
        post["competitor"] = names[raw["competitor"].casefold()]
        if raw.get("post_type") and raw["post_type"] not in POST_TYPES:
            raise WatchError(f"{where}: post_type must be one of {POST_TYPES}")
    if kind == "signal":
        post["score"] = score_signal(raw.get("score_breakdown"))
        if not (raw.get("problem") or "").strip():
            raise WatchError(f"{where}: a signal must state the problem the person described")
    draft = (raw.get("reply_draft") or "").strip()
    if draft:
        if kind != "signal":
            raise WatchError(f"{where}: reply drafts are only for problem signals; "
                             "competitor responses belong on the business's own feed")
        if platform == "x" and len(draft) > X_REPLY_LIMIT:
            raise WatchError(f"{where}: X reply draft is {len(draft)} characters; the limit is {X_REPLY_LIMIT}")
        post["reply_draft"] = draft
    return post


def record_scan(business_id: str, scan: dict, root: Optional[Path] = None,
                now: Optional[datetime] = None) -> dict:
    """Validate and store one scan. Returns counts of new and already-seen posts."""
    watchlist = load_watchlist(business_id, root)
    business = load_business(business_id, root)
    scanned_at = scan.get("scanned_at") or now_iso(now)
    parse_iso(scanned_at)
    platforms = scan.get("platforms") or {}
    status = {}
    for p in PLATFORMS:
        enabled = watchlist["platforms"].get(p, True)
        info = platforms.get(p)
        if not enabled:
            status[p] = {"scanned": False, "enabled": False, "reason": "turned off in the watchlist"}
            continue
        if info is None:
            status[p] = {"scanned": False, "enabled": True, "reason": "not reported by this scan",
                         "fix": "scan it, or record why it could not be read"}
            continue
        if not isinstance(info.get("scanned"), bool):
            raise WatchError(f"platforms.{p}.scanned must be true or false")
        if not info["scanned"] and not (info.get("reason") or "").strip():
            raise WatchError(f"platforms.{p}: say why it was not scanned")
        status[p] = {"scanned": info["scanned"], "enabled": True, "reason": info.get("reason"),
                     "fix": info.get("fix"), "searches": info.get("searches"),
                     "posts_opened": info.get("posts_opened")}
    posts = [_check_post(raw, i, watchlist) for i, raw in enumerate(scan.get("posts") or [])]
    for post in posts:
        if not status[post["platform"]]["scanned"]:
            raise WatchError(f"{post['permalink']} is a {post['platform']} post, but this scan says "
                             f"{post['platform']} was not scanned")
    drafts = [p["reply_draft"] for p in posts if p.get("reply_draft")]
    if len(drafts) != len(set(d.casefold() for d in drafts)):
        raise WatchError("two reply drafts are identical; vary the help, not just the wording")
    seen_keys = set()
    for post in posts:
        if post["key"] in seen_keys:
            raise WatchError(f"{post['permalink']} appears twice in this scan")
        seen_keys.add(post["key"])

    store = load_collection(business_id, "watch_posts", root)
    scans = load_collection(business_id, "watch_scans", root)
    scan_id = f"scan-{len(scans['items']) + 1:04d}"
    new, already = [], []
    for post in posts:
        prior = store["items"].get(post["key"])
        if prior:
            already.append(post["key"])
            prior.setdefault("seen_in", []).append(scan_id)
            continue
        post.update(first_seen_scan=scan_id, first_seen_at=scanned_at, seen_in=[scan_id])
        store["items"][post["key"]] = post
        new.append(post["key"])
    tz_name = business.get("timezone") or "UTC"
    record = {"id": scan_id, "scanned_at": scanned_at,
              "local_date": local_date(parse_iso(scanned_at), tz_name).isoformat(), "timezone": tz_name,
              "window_start": scan.get("window_start"), "window_end": scan.get("window_end"),
              "platforms": status, "new_posts": new, "already_seen": already,
              "below_threshold": scan.get("below_threshold"),
              "topic_counts": scan.get("topic_counts"), "notes": scan.get("notes") or []}
    scans["items"][scan_id] = record
    save_collection(business_id, "watch_posts", store, root)
    save_collection(business_id, "watch_scans", scans, root)
    return {"schema_version": SCHEMA_VERSION, "scan_id": scan_id, "new": len(new),
            "already_seen": len(already),
            "warnings": [f"{p} not scanned: {s['reason']}" for p, s in status.items()
                         if s["enabled"] and not s["scanned"]]}


def seen(business_id: str, url: str, root: Optional[Path] = None) -> dict:
    key, display = post_key(url)
    post = load_collection(business_id, "watch_posts", root)["items"].get(key)
    return {"url": display, "seen": post is not None,
            "first_seen_at": post.get("first_seen_at") if post else None,
            "kind": post.get("kind") if post else None}


# ---------------------------------------------------------------------- digest

def _latest_scan(scans: dict, scan_id: Optional[str]) -> dict:
    if not scans["items"]:
        raise WatchError("no scans recorded yet; run a scan and `open-gtm watch record-scan` first")
    if scan_id:
        if scan_id not in scans["items"]:
            raise WatchError(f"unknown scan {scan_id!r}")
        return scans["items"][scan_id]
    return scans["items"][sorted(scans["items"])[-1]]


def trends(business_id: str, period_days: int = 7, root: Optional[Path] = None,
           now: Optional[datetime] = None) -> dict:
    """Topic counts for the latest period vs the one before, with denominators."""
    now = now or datetime.now(timezone.utc)
    business = load_business(business_id, root)
    watchlist = load_watchlist(business_id, root)
    tz_name = business.get("timezone") or "UTC"
    today = local_date(now, tz_name)
    cur_start = today - timedelta(days=period_days - 1)
    prev_start = cur_start - timedelta(days=period_days)
    scans = list(load_collection(business_id, "watch_scans", root)["items"].values())
    posts = load_collection(business_id, "watch_posts", root)["items"]

    def bucket(d: date) -> Optional[str]:
        if cur_start <= d <= today:
            return "current"
        if prev_start <= d < cur_start:
            return "previous"
        return None

    totals = {"current": {"scans": 0, "scanned": 0, "explicit": True},
              "previous": {"scans": 0, "scanned": 0, "explicit": True}}
    counts: Dict[str, Dict[str, int]] = {"current": {}, "previous": {}}
    for scan in scans:
        b = bucket(date.fromisoformat(scan["local_date"]))
        if not b:
            continue
        totals[b]["scans"] += 1
        opened = [s.get("posts_opened") for s in scan["platforms"].values() if s.get("scanned")]
        if scan.get("topic_counts") is not None and all(isinstance(o, int) for o in opened):
            totals[b]["scanned"] += sum(opened)
            for topic, n in scan["topic_counts"].items():
                counts[b][topic] = counts[b].get(topic, 0) + int(n)
        else:
            totals[b]["explicit"] = False
            kept = [posts[k] for k in scan["new_posts"] if k in posts]
            totals[b]["scanned"] += len(kept)
            for post in kept:
                for topic in post.get("topics") or []:
                    counts[b][topic] = counts[b].get(topic, 0) + 1
    topics = list(dict.fromkeys(list(watchlist.get("topics", [])) + sorted(
        set(counts["current"]) | set(counts["previous"]))))
    rows = []
    for topic in topics:
        cur, prev = counts["current"].get(topic, 0), counts["previous"].get(topic, 0)
        cd, pd = totals["current"]["scanned"], totals["previous"]["scanned"]
        if not cd:
            direction = "no data"
        elif not pd:
            direction = "no earlier data"
        else:
            cr, pr = cur / cd, prev / pd
            direction = "rising" if cr > pr * 1.25 else "falling" if cr < pr * 0.8 else "steady"
        small = cur + prev < DIRECTIONAL_BELOW or (cd and pd and not 0.5 <= cd / pd <= 2)
        rows.append({"topic": topic, "current": cur, "current_scanned": cd, "previous": prev,
                     "previous_scanned": pd, "direction": direction,
                     "directional_only": bool(small) or direction in ("no data", "no earlier data")})
    caveats = ["Counts come from what was searched and visible, not a random sample of all posts."]
    if not (totals["current"]["explicit"] and totals["previous"]["explicit"]):
        caveats.append("Some scans did not record topic counts and posts opened, so those counts use "
                       "only the posts that were kept; treat them as rough.")
    return {"schema_version": SCHEMA_VERSION, "period_days": period_days, "timezone": tz_name,
            "current": {"start": cur_start.isoformat(), "end": today.isoformat(), **totals["current"]},
            "previous": {"start": prev_start.isoformat(),
                         "end": (cur_start - timedelta(days=1)).isoformat(), **totals["previous"]},
            "topics": rows, "caveats": caveats}


def build_digest(business_id: str, scan_id: Optional[str] = None, root: Optional[Path] = None,
                 now: Optional[datetime] = None) -> dict:
    business = load_business(business_id, root)
    scans = load_collection(business_id, "watch_scans", root)
    scan = _latest_scan(scans, scan_id)
    posts = load_collection(business_id, "watch_posts", root)["items"]
    new = [posts[k] for k in scan["new_posts"] if k in posts]
    signals = sorted((p for p in new if p["kind"] == "signal"), key=lambda p: -p["score"]["total"])
    trend = trends(business_id, 7, root, now or parse_iso(scan["scanned_at"]))
    return {"schema_version": SCHEMA_VERSION, "business_id": business_id,
            "business_name": business.get("name"), "scan": scan,
            "warnings": [{"platform": p, "reason": s.get("reason"), "fix": s.get("fix")}
                         for p, s in scan["platforms"].items() if s["enabled"] and not s["scanned"]],
            "reply": [p for p in signals if p["score"]["band"] == "reply"],
            "look": [p for p in signals if p["score"]["band"] == "look"],
            "below_count": sum(1 for p in signals if p["score"]["band"] == "below")
            + int(scan.get("below_threshold") or 0),
            "competitors": [p for p in new if p["kind"] == "competitor"],
            "trends": trend, "already_seen": len(scan["already_seen"]),
            "draft_only": True}


_PLATFORM_NAMES = {"x": "X", "linkedin": "LinkedIn"}


def _engagement(post: dict) -> str:
    parts = [f"{post[m]} {m}" for m in ("views", "likes", "replies", "shares") if post.get(m) is not None]
    return (", ".join(parts) + f" (seen {post['observed_at']})") if parts else "engagement not visible"


def digest_markdown(d: dict) -> str:
    scan = d["scan"]
    out: List[str] = []
    for w in d["warnings"]:
        fix = f" Fix: {w['fix']}." if w.get("fix") else ""
        out.append(f"⚠ {_PLATFORM_NAMES[w['platform']]} wasn't scanned today: {w['reason']}.{fix}")
    if out:
        out.append("")
    out.append(f"OpenGTM scan — {d['business_name']} — {scan['local_date']} ({scan['timezone']})")
    if scan.get("window_start") or scan.get("window_end"):
        out.append(f"Covered: {scan.get('window_start') or '?'} to {scan.get('window_end') or '?'}")
    out += ["", f"## Reply to these ({len(d['reply'])})"]
    if not d["reply"]:
        out.append("None today.")
    for i, p in enumerate(d["reply"], 1):
        b = p["score_breakdown"]
        out += [f"{i}. {p['score']['total']}/100 — {_PLATFORM_NAMES[p['platform']]} — "
                f"{p.get('author_description') or p.get('author') or 'author not recorded'}",
                f"   {p['problem']}",
                f"   Link: {p['permalink']}",
                "   Breakdown: " + " · ".join(f"{k} {b[k]}/{m}" for k, m in SIGNAL_MAX.items()),
                f"   Reply draft: \"{p['reply_draft']}\"" if p.get("reply_draft") else "   Reply draft: (none)"]
    out += ["", f"## Competitor activity ({len(d['competitors'])})"]
    if not d["competitors"]:
        out.append("None today.")
    for p in d["competitors"]:
        out += [f"- {p['competitor']} — {p.get('post_type') or 'other'} — {p['summary']} — {_engagement(p)}",
                f"  So what: {p.get('so_what') or 'nothing to act on'}",
                f"  Link: {p['permalink']}"]
    t = d["trends"]
    out += ["", f"## Trends (last {t['period_days']} days vs the {t['period_days']} before)"]
    if not t["topics"]:
        out.append("No topics tracked yet.")
    for r in t["topics"]:
        tag = " — directional only" if r["directional_only"] else ""
        out.append(f"- {r['topic']}: {r['current']} of {r['current_scanned']} posts scanned "
                   f"(previous: {r['previous']} of {r['previous_scanned']}) — {r['direction']}{tag}")
    for c in t["caveats"]:
        out.append(f"  Note: {c}")
    out += ["", f"## Worth a look ({len(d['look'])})"]
    if not d["look"]:
        out.append("None today.")
    for p in d["look"]:
        out.append(f"- {p['score']['total']}/100 — {p['problem']} — {p['permalink']}")
    out += ["", "## Scan notes"]
    for key, s in scan["platforms"].items():
        name = _PLATFORM_NAMES[key]
        if not s["enabled"]:
            out.append(f"- {name}: off in the watchlist")
        elif not s["scanned"]:
            out.append(f"- {name}: not scanned ({s.get('reason')})")
        else:
            kept = sum(1 for p in d["reply"] + d["look"] + d["competitors"] if p["platform"] == key)
            out.append(f"- {name}: {s.get('searches') if s.get('searches') is not None else '?'} searches, "
                       f"{s.get('posts_opened') if s.get('posts_opened') is not None else '?'} posts opened, "
                       f"{kept} listed")
    out.append(f"- Under 50 and not listed: {d['below_count']}")
    out.append(f"- Already surfaced before and skipped: {d['already_seen']}")
    for note in scan.get("notes") or []:
        out.append(f"- {note}")
    out += ["", "Drafts only: nothing was posted, replied to, liked, or sent."]
    return "\n".join(out) + "\n"
