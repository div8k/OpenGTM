"""`open-gtm` command-line interface. Machine-readable output is JSON with a
schema_version; --csv is offered where a table is natural."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import List, Optional

from . import SCHEMA_VERSION, __version__, watch
from .adapters import NotConfigured, UnsupportedOperation, integration_status
from .auth import CAPABILITIES, execute_action, grant, load_authorization, read_audit, revoke
from .creators import CreatorImportError, import_csv, rank, results_to_csv
from .ops import add_task, build_review, build_today, create_campaign, switch_currency, switch_timezone
from .package import PackageError, build_package
from .research import db as rdb
from .research import pipeline as rp
from .skillcheck import validate_repo, validate_skill
from .states import PIPELINES, TransitionError, new_record, transition
from .store import (StoreError, delete_business, export_business, init_business, list_businesses,
                    load_business, load_collection, save_business, save_collection, set_field)
from .util import find_repo_root, read_json


def _out(data) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=False, default=str))


def _repo(args) -> Path:
    root = Path(args.repo).resolve() if getattr(args, "repo", None) else find_repo_root()
    if root is None:
        raise SystemExit("error: could not find the repository (skills/open-gtm/SKILL.md); pass --repo")
    return root


def _business(args) -> str:
    if args.business:
        return args.business
    known = list_businesses()
    if len(known) == 1:
        return known[0]
    raise SystemExit("error: pass --business <id>" + (f" (known: {', '.join(known)})" if known else
                                                      "; none exist yet, run `open-gtm init-business`"))


# ------------------------------------------------------------------ commands

def cmd_init_business(args) -> int:
    _out(init_business(args.id, args.name, timezone_name=args.timezone, currency=args.currency))
    return 0


def cmd_business(args) -> int:
    bid = _business(args)
    if args.action == "show":
        _out(load_business(bid))
    elif args.action == "list":
        _out({"schema_version": SCHEMA_VERSION, "businesses": list_businesses()})
    elif args.action == "set":
        if not args.key:
            raise SystemExit("error: --key is required")
        business = load_business(bid)
        value = None if args.unknown else args.value
        if value is not None:
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                pass
        set_field(business, args.key, value, source_kind=args.source, source_ref=args.ref)
        save_business(business)
        _out(business["fields"][args.key])
    elif args.action == "export":
        data = export_business(bid)
        if args.out:
            Path(args.out).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            _out({"exported": args.out})
        else:
            _out(data)
    elif args.action == "delete":
        if not args.yes:
            raise SystemExit(f"error: this permanently deletes all stored data for '{bid}'. "
                             "Re-run with --yes to confirm.")
        _out({"deleted": delete_business(bid), "business_id": bid})
    elif args.action == "currency":
        if not (args.value and args.rate and args.rate_date):
            raise SystemExit("error: --value NEW_CURRENCY --rate R --rate-date YYYY-MM-DD are required")
        _out(switch_currency(bid, args.value, rate=args.rate, rate_date=args.rate_date))
    elif args.action == "timezone":
        if not args.value:
            raise SystemExit("error: --value TIMEZONE is required")
        _out(switch_timezone(bid, args.value))
    return 0


def cmd_validate(args) -> int:
    root = _repo(args)
    s_errors, s_warnings = validate_skill(root / "skills" / "open-gtm")
    r_errors, r_warnings, summary = validate_repo(root)
    errors = s_errors + r_errors
    _out({"schema_version": SCHEMA_VERSION, "ok": not errors, "errors": errors,
          "warnings": s_warnings + r_warnings, "summary": summary})
    return 1 if errors else 0


def cmd_package(args) -> int:
    try:
        _out(build_package(_repo(args), args.target, Path(args.out) if args.out else None))
    except PackageError as exc:
        _out({"ok": False, "problems": exc.problems})
        return 1
    return 0


def cmd_creators(args) -> int:
    bid = _business(args)
    coll = load_collection(bid, "creators")
    if args.action == "import":
        creators = import_csv(Path(args.path))
        added = updated = 0
        for c in creators:
            existing = coll["items"].get(c["id"])
            if existing:
                c["state"], c["history"] = existing["state"], existing["history"]
                c["paused_from"], c["next_task"] = existing.get("paused_from"), existing.get("next_task")
                updated += 1
            else:
                c.update({k: v for k, v in new_record(PIPELINES["creator"], c["id"], args.actor,
                                                      f"imported from {Path(args.path).name}").items()
                          if k not in c})
                added += 1
            coll["items"][c["id"]] = c
        save_collection(bid, "creators", coll)
        _out({"added": added, "updated": updated, "total": len(coll["items"])})
    elif args.action == "rank":
        campaign = read_json(Path(args.campaign))
        if campaign is None:
            raise SystemExit(f"error: campaign file {args.campaign} not found")
        report = rank(list(coll["items"].values()), campaign)
        if args.csv:
            sys.stdout.write(results_to_csv(report))
        else:
            _out(report)
    elif args.action == "list":
        _out([{"id": c["id"], "name": c["name"], "state": c.get("state")} for c in coll["items"].values()])
    return 0


def _pipeline_cmd(args, coll_name: str, pipeline_name: str) -> int:
    bid = _business(args)
    coll = load_collection(bid, coll_name)
    pipe = PIPELINES[pipeline_name]
    if args.action == "add":
        if args.id in coll["items"]:
            raise SystemExit(f"error: {args.id} already exists")
        rec = new_record(pipe, args.id, args.actor, args.evidence or "added manually", name=args.name or args.id)
        coll["items"][args.id] = rec
    elif args.action == "move":
        rec = coll["items"].get(args.id)
        if rec is None:
            raise SystemExit(f"error: {args.id} not found")
        transition(pipe, rec, args.to, actor=args.actor, evidence=args.evidence or "",
                   evidence_kind=args.evidence_kind, next_task=args.next_task)
    elif args.action == "list":
        _out([{"id": r["id"], "name": r.get("name"), "state": r.get("state"),
               "next_task": r.get("next_task")} for r in coll["items"].values()])
        return 0
    save_collection(bid, coll_name, coll)
    _out(coll["items"][args.id])
    return 0


def cmd_creator_state(args) -> int:
    return _pipeline_cmd(args, "creators", "creator")


def cmd_prospects(args) -> int:
    return _pipeline_cmd(args, "prospects", "sales")


def cmd_campaign(args) -> int:
    bid = _business(args)
    if args.action == "create":
        spec = read_json(Path(args.spec)) if args.spec else {}
        if spec is None:
            raise SystemExit(f"error: {args.spec} not found")
        for key in ("name", "goal", "currency"):
            if getattr(args, key, None):
                spec[key] = getattr(args, key)
        _out(create_campaign(bid, spec))
    else:
        _out(list(load_collection(bid, "campaigns")["items"].values()))
    return 0


def cmd_task(args) -> int:
    _out(add_task(_business(args), args.title, due=args.due, minutes=args.minutes,
                  blocked_by=args.blocked_by, owner=args.owner))
    return 0


def cmd_experiment(args) -> int:
    bid = _business(args)
    coll = load_collection(bid, "experiments")
    spec = read_json(Path(args.spec))
    if not spec or not spec.get("id") or not spec.get("hypothesis"):
        raise SystemExit("error: the experiment file needs at least 'id' and 'hypothesis'")
    spec["business_id"] = bid
    coll["items"][spec["id"]] = spec
    save_collection(bid, "experiments", coll)
    _out(spec)
    return 0


def cmd_today(args) -> int:
    report = build_today(_business(args))
    report["dry_run"] = True
    report["note"] = "Read-only: `today` never sends, posts, or spends."
    _out(report)
    return 0


def cmd_review(args) -> int:
    _out(build_review(_business(args), args.period))
    return 0


def cmd_auth(args) -> int:
    bid = _business(args)
    if args.action == "show":
        _out(load_authorization(bid))
    elif args.action == "grant":
        _out(grant(bid, args.capabilities, granted_by=args.granted_by, spend_cap=args.spend_cap,
                   currency=args.currency, messages_per_day=args.messages_per_day,
                   expires_at=args.expires_at, audience=args.audience,
                   content_policy=args.content_policy))
    elif args.action == "revoke":
        _out(revoke(bid, revoked_by=args.granted_by or "owner"))
    elif args.action == "log":
        _out(read_audit(bid))
    return 0


def cmd_action(args) -> int:
    action = read_json(Path(args.spec))
    if action is None:
        raise SystemExit(f"error: {args.spec} not found")
    result = execute_action(_business(args), action, dry_run=args.dry_run)
    _out(result)
    return 0 if result["status"] in ("drafted", "executed", "dry_run", "duplicate_skipped") else 2


def cmd_watch(args) -> int:
    bid = _business(args)
    if args.action == "setup":
        if not args.file:
            raise SystemExit("error: watch setup needs a watchlist JSON file")
        data = read_json(Path(args.file))
        if data is None:
            raise SystemExit(f"error: {args.file} not found")
        _out(watch.save_watchlist(bid, data))
    elif args.action == "show":
        _out(watch.load_watchlist(bid))
    elif args.action == "record-scan":
        if not args.file:
            raise SystemExit("error: watch record-scan needs a scan JSON file")
        data = read_json(Path(args.file))
        if data is None:
            raise SystemExit(f"error: {args.file} not found")
        _out(watch.record_scan(bid, data))
    elif args.action == "digest":
        d = watch.build_digest(bid, args.scan)
        if args.json:
            _out(d)
        else:
            text = watch.digest_markdown(d)
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
            sys.stdout.write(text)
    elif args.action == "trends":
        _out(watch.trends(bid, args.days))
    elif args.action == "seen":
        if not args.file:
            raise SystemExit("error: watch seen needs a post URL")
        _out(watch.seen(bid, args.file))
    return 0


def cmd_status(args) -> int:
    _out({"version": __version__, "schema_version": SCHEMA_VERSION, "integrations": integration_status()})
    return 0


def _conn(args):
    return rdb.connect(Path(args.db) if args.db else None)


def cmd_research(args) -> int:
    conn = _conn(args)
    try:
        if args.action == "discover":
            if args.from_file:
                res = rp.discover_from_file(conn, Path(args.from_file), args.category)
            elif args.sitemap:
                res = rp.discover_from_index(conn, args.sitemap, args.category, kind="sitemap",
                                             max_requests=args.max_requests)
            elif args.feed:
                res = rp.discover_from_index(conn, args.feed, args.category, kind="feed",
                                             max_requests=args.max_requests)
            elif args.discover_query:
                res = rp.discover_from_search(conn, args.discover_query, args.category,
                                              max_requests=args.max_requests)
            else:
                raise SystemExit("error: give --from-file, --sitemap, --feed, or --query")
            _out(res)
        elif args.action == "ingest":
            _out(rp.ingest(conn, max_sources=args.max_sources, max_requests=args.max_requests,
                           max_runtime=args.max_runtime, min_interval=args.min_interval))
        elif args.action == "review":
            if args.apply:
                items = read_json(Path(args.apply))
                items = items if isinstance(items, list) else items.get("reviews", [])
                res = rp.apply_reviews(conn, items)
                _out(res)
                return 1 if res["failed"] else 0
            pending = rp.pending_reviews(conn, args.limit)
            _out({"schema_version": SCHEMA_VERSION, "pending": pending,
                  "template": rp.review_template(pending[0]["document_id"]) if pending else None,
                  "how_to_apply": "Fill one template per document after reading it, then run "
                                  "`open-gtm research review --apply reviews.json`."})
        elif args.action == "coverage":
            report = rp.coverage(conn, rp.load_seed_sources(find_repo_root()))
            if args.markdown:
                text = rp.coverage_markdown(report)
                if args.out:
                    Path(args.out).write_text(text, encoding="utf-8")
                print(text)
            else:
                _out(report)
        elif args.action == "search":
            _out(rp.search(conn, args.query, rp.load_seed_sources(find_repo_root()), args.limit))
    finally:
        conn.close()
    return 0


# -------------------------------------------------------------------- parser

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="open-gtm", description="OpenGTM optional toolkit.")
    p.add_argument("--version", action="version", version=f"open-gtm {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def with_business(sp):
        sp.add_argument("--business", help="business id (optional when only one exists)")
        return sp

    sp = sub.add_parser("init-business", help="create private state for a business")
    sp.add_argument("id"); sp.add_argument("--name", required=True)
    sp.add_argument("--timezone"); sp.add_argument("--currency")
    sp.set_defaults(func=cmd_init_business)

    sp = with_business(sub.add_parser("business", help="show, set, export, or delete business data"))
    sp.add_argument("action", choices=["show", "list", "set", "export", "delete", "currency", "timezone"])
    sp.add_argument("--key"); sp.add_argument("--value"); sp.add_argument("--unknown", action="store_true")
    sp.add_argument("--source", default="user", choices=["user", "url", "file", "inference"])
    sp.add_argument("--ref"); sp.add_argument("--out"); sp.add_argument("--yes", action="store_true")
    sp.add_argument("--rate"); sp.add_argument("--rate-date")
    sp.set_defaults(func=cmd_business)

    sp = sub.add_parser("validate", help="validate the skill, schemas, seed data, and eval fixtures")
    sp.add_argument("--repo"); sp.set_defaults(func=cmd_validate)

    sp = sub.add_parser("package", help="build the uploadable skill ZIP")
    sp.add_argument("--target", default="claude"); sp.add_argument("--out"); sp.add_argument("--repo")
    sp.set_defaults(func=cmd_package)

    sp = with_business(sub.add_parser("creators", help="import and rank creators"))
    sp.add_argument("action", choices=["import", "rank", "list"])
    sp.add_argument("path", nargs="?"); sp.add_argument("--campaign")
    sp.add_argument("--csv", action="store_true"); sp.add_argument("--actor", default="owner")
    sp.set_defaults(func=cmd_creators)

    for name, func, help_text in (("creator-state", cmd_creator_state, "creator pipeline states"),
                                  ("prospects", cmd_prospects, "sales pipeline states")):
        sp = with_business(sub.add_parser(name, help=help_text))
        sp.add_argument("action", choices=["add", "move", "list"])
        sp.add_argument("id", nargs="?"); sp.add_argument("--name"); sp.add_argument("--to")
        sp.add_argument("--actor", default="owner"); sp.add_argument("--evidence")
        sp.add_argument("--evidence-kind", default="observation"); sp.add_argument("--next-task")
        sp.set_defaults(func=func)

    sp = with_business(sub.add_parser("campaign", help="create or list campaigns"))
    sp.add_argument("action", choices=["create", "list"]); sp.add_argument("--spec")
    sp.add_argument("--name"); sp.add_argument("--goal"); sp.add_argument("--currency")
    sp.set_defaults(func=cmd_campaign)

    sp = with_business(sub.add_parser("task", help="add a task"))
    sp.add_argument("title"); sp.add_argument("--due"); sp.add_argument("--minutes", type=int)
    sp.add_argument("--blocked-by"); sp.add_argument("--owner", default="owner")
    sp.set_defaults(func=cmd_task)

    sp = with_business(sub.add_parser("experiment", help="record an experiment from a JSON file"))
    sp.add_argument("spec"); sp.set_defaults(func=cmd_experiment)

    sp = with_business(sub.add_parser("today", help="prioritized work queue (read-only)"))
    sp.add_argument("--dry-run", action="store_true", help="accepted for clarity; today is always read-only")
    sp.set_defaults(func=cmd_today)

    sp = with_business(sub.add_parser("review", help="periodic review from recorded results"))
    sp.add_argument("--period", default="weekly", choices=["weekly", "monthly"])
    sp.set_defaults(func=cmd_review)

    sp = with_business(sub.add_parser("auth", help="authorization scope and activity log"))
    sp.add_argument("action", choices=["show", "grant", "revoke", "log"])
    sp.add_argument("--capabilities", nargs="+", choices=list(CAPABILITIES), default=[])
    sp.add_argument("--granted-by"); sp.add_argument("--spend-cap", type=float)
    sp.add_argument("--currency"); sp.add_argument("--messages-per-day", type=int)
    sp.add_argument("--expires-at"); sp.add_argument("--audience"); sp.add_argument("--content-policy")
    sp.set_defaults(func=cmd_auth)

    sp = with_business(sub.add_parser("action", help="run one action under the saved authorization"))
    sp.add_argument("spec"); sp.add_argument("--dry-run", action="store_true")
    sp.set_defaults(func=cmd_action)

    sp = with_business(sub.add_parser("watch", help="competitor, trend, and problem-signal scans"))
    sp.add_argument("action", choices=["setup", "show", "record-scan", "digest", "trends", "seen"])
    sp.add_argument("file", nargs="?", help="watchlist.json, scan.json, or a post URL (for seen)")
    sp.add_argument("--scan", help="scan id for digest (default: latest)")
    sp.add_argument("--days", type=int, default=7, help="trend period in days")
    sp.add_argument("--json", action="store_true", help="digest as JSON instead of Markdown")
    sp.add_argument("--out", help="also write the Markdown digest to this file")
    sp.set_defaults(func=cmd_watch)

    sp = sub.add_parser("status", help="version and which integrations are live")
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("research", help="resumable research pipeline")
    sp.add_argument("action", choices=["discover", "ingest", "review", "coverage", "search"])
    sp.add_argument("query", nargs="?"); sp.add_argument("--db")
    sp.add_argument("--category", default="playbooks", choices=list(rp.CATEGORIES))
    sp.add_argument("--from-file"); sp.add_argument("--sitemap"); sp.add_argument("--feed")
    sp.add_argument("--query", dest="discover_query", help="search query (needs a search provider)")
    sp.add_argument("--max-requests", type=int, default=25)
    sp.add_argument("--max-sources", type=int, default=50)
    sp.add_argument("--max-runtime", type=float, default=600.0)
    sp.add_argument("--min-interval", type=float, default=1.0)
    sp.add_argument("--resume", action="store_true", help="continue from the last checkpoint (default behaviour)")
    sp.add_argument("--queue", default="pending"); sp.add_argument("--limit", type=int, default=8)
    sp.add_argument("--apply"); sp.add_argument("--markdown", action="store_true"); sp.add_argument("--out")
    sp.set_defaults(func=cmd_research)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "research" and args.action == "search" and not args.query:
        parser.error("research search needs a query")
    if args.command == "creators" and args.action == "import" and not args.path:
        parser.error("creators import needs a CSV path")
    if args.command == "creators" and args.action == "rank" and not args.campaign:
        parser.error("creators rank needs --campaign campaign.json")
    if args.command in ("creator-state", "prospects") and args.action in ("add", "move") and not args.id:
        parser.error("an id is required")
    try:
        return args.func(args)
    except SystemExit as exc:
        if isinstance(exc.code, str):   # a user-facing error message
            print(exc.code, file=sys.stderr)
            return 1
        raise
    except NotConfigured as exc:
        _out({"status": "not_configured", "capability": exc.capability, "message": str(exc)})
        return 3
    except (StoreError, CreatorImportError, TransitionError, UnsupportedOperation, ValueError,
            watch.WatchError,
            FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
