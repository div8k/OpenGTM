import contextlib
import io
import json
import unittest
from datetime import datetime, timezone

from open_gtm.cli import main
from open_gtm.store import init_business
from open_gtm.watch import (WatchError, build_digest, digest_markdown, load_watchlist, post_key,
                            record_scan, save_watchlist, score_signal, seen, trends)

from .helpers import TempHome

# Everything below is fictional. Post ids are made up.
WATCHLIST = {
    "platforms": {"x": True, "linkedin": True},
    "competitors": [{"name": "RivalBooks", "x_handle": "@rivalbooks",
                     "linkedin_url": "https://www.linkedin.com/company/rivalbooks"}],
    "topics": ["reconciliation", "month-end"],
    "problem_phrases": ["bank lines don't match", "month-end reconciliation takes forever"],
    "regions": ["Canada"],
    "scan_time": "07:00",
}
GOOD = {"problem": 35, "buyer": 15, "intent": 15, "recency": 15, "reach": 10, "location": 5}   # 95
LOOK = {"problem": 20, "buyer": 10, "intent": 8, "recency": 10, "reach": 5, "location": 5}    # 58
LOW = {"problem": 5, "buyer": 0, "intent": 3, "recency": 5, "reach": 5, "location": 0}        # 18


def signal(pid, breakdown=GOOD, platform="x", draft="Matching by amount first, then date, clears most of these.", **kw):
    url = (f"https://x.com/someone/status/{pid}" if platform == "x"
           else f"https://www.linkedin.com/feed/update/urn:li:activity:{pid}/")
    post = {"permalink": url, "kind": "signal", "author_description": "bookkeeper, small firm (fictional)",
            "summary": "Asks for a faster way to reconcile bank lines at month-end.",
            "problem": "Month-end reconciliation takes a full day", "topics": ["reconciliation"],
            "score_breakdown": breakdown}
    if draft:
        post["reply_draft"] = draft
    post.update(kw)
    return post


QUOTE_HI = {"topic": 30, "audience": 15, "freshness": 15, "author": 10, "angle": 15, "fit": 5}   # 90
QUOTE_MID = {"topic": 15, "audience": 10, "freshness": 10, "author": 5, "angle": 5, "fit": 5}   # 50


def quote(pid, breakdown=QUOTE_HI, draft="Agree on the month-end crunch. We built suggest-then-confirm matching for exactly this.", **kw):
    post = {"permalink": f"https://x.com/industryvoice/status/{pid}", "kind": "quote",
            "author_description": "accounting newsletter (fictional)",
            "summary": "Thread arguing small firms lose a day a month to reconciliation.",
            "angle": "We can add how suggest-then-confirm matching handles the awkward lines.",
            "quote_breakdown": breakdown}
    if draft:
        post["quote_draft"] = draft
    post.update(kw)
    return post


def comment(cid, parent="https://x.com/industryvoice/status/5000000000001", breakdown=GOOD,
            draft="If the mismatches are part-payments, grouping by customer first helps a lot.", **kw):
    url = f"https://x.com/commenter/status/{cid}"
    post = {"permalink": url, "parent_permalink": parent, "kind": "comment",
            "author_description": "practice owner, 4 staff (fictional)",
            "summary": "Replies that their team spends two days on bank reconciliation.",
            "problem": "Bank reconciliation takes their team two days a month",
            "score_breakdown": breakdown}
    if draft:
        post["reply_draft"] = draft
    post.update(kw)
    return post


def scan(posts, x=True, linkedin=True, when="2026-11-30T12:00:00+00:00", **kw):
    platforms = {}
    if x is not None:
        platforms["x"] = ({"scanned": True, "searches": 6, "posts_opened": 40} if x
                          else {"scanned": False, "reason": "signed out of X", "fix": "sign in to X in the browser"})
    if linkedin is not None:
        platforms["linkedin"] = ({"scanned": True, "searches": 4, "posts_opened": 25} if linkedin
                                 else {"scanned": False, "reason": "search only showed old posts",
                                       "fix": "sign in to LinkedIn in the browser"})
    return {"scanned_at": when, "platforms": platforms, "posts": posts, **kw}


class PostKeyTests(unittest.TestCase):
    def test_same_x_post_any_url_form(self):
        keys = {post_key(u)[0] for u in (
            "https://x.com/acme/status/1234567890123",
            "https://twitter.com/acme/status/1234567890123?s=20&t=abc",
            "https://mobile.twitter.com/acme/status/1234567890123/",
            "https://api.fxtwitter.com/acme/status/1234567890123")}
        self.assertEqual(keys, {"x:1234567890123"})
        self.assertEqual(post_key("https://twitter.com/acme/status/1234567890123")[1],
                         "https://x.com/acme/status/1234567890123")

    def test_same_linkedin_post_any_url_form(self):
        keys = {post_key(u)[0] for u in (
            "https://www.linkedin.com/feed/update/urn:li:activity:7341230934437916672/",
            "https://www.linkedin.com/feed/update/urn%3Ali%3Aactivity%3A7341230934437916672",
            "https://www.linkedin.com/posts/someone_topic-activity-7341230934437916672-Dsxp")}
        self.assertEqual(keys, {"li:7341230934437916672"})

    def test_rejects_profiles_and_other_sites(self):
        for bad in ("https://x.com/acme", "https://www.linkedin.com/in/someone",
                    "https://example.com/post/1", "not a url"):
            with self.assertRaises(WatchError):
                post_key(bad)


class CommentKeyTests(unittest.TestCase):
    def test_linkedin_comment_is_not_its_post(self):
        post = post_key("https://www.linkedin.com/feed/update/urn:li:activity:7341230934437916672/")[0]
        c1 = post_key("https://www.linkedin.com/feed/update/urn:li:activity:7341230934437916672"
                      "?commentUrn=urn%3Ali%3Acomment%3A%28activity%3A7341230934437916672%2C7341300000000000001%29")[0]
        c2 = post_key("https://www.linkedin.com/feed/update/urn:li:activity:7341230934437916672"
                      "?dashCommentUrn=urn%3Ali%3Afsd_comment%3A%287341300000000000001%2Curn%3Ali%3Aactivity%3A7341230934437916672%29")[0]
        self.assertEqual(post, "li:7341230934437916672")
        self.assertEqual(c1, "li-comment:7341230934437916672:7341300000000000001")
        self.assertEqual(c1, c2)


class ScoreTests(unittest.TestCase):
    def test_bands(self):
        self.assertEqual(score_signal(GOOD), {"total": 95, "band": "reply"})
        self.assertEqual(score_signal(LOOK)["band"], "look")
        self.assertEqual(score_signal(LOW)["band"], "below")

    def test_rejects_out_of_range_or_missing(self):
        with self.assertRaises(WatchError):
            score_signal({**GOOD, "problem": 40})
        with self.assertRaises(WatchError):
            score_signal({"problem": 35})
        with self.assertRaises(WatchError):
            score_signal(None)


class WatchTests(TempHome):
    def setUp(self):
        super().setUp()
        init_business("ledgerline", "Ledgerline (fictional)", timezone_name="America/Toronto", currency="CAD")
        save_watchlist("ledgerline", WATCHLIST)

    def test_watchlist_validation(self):
        self.assertEqual(load_watchlist("ledgerline")["competitors"][0]["x_handle"], "rivalbooks")
        with self.assertRaises(WatchError):
            save_watchlist("ledgerline", {**WATCHLIST, "competitors": [{"x_handle": "nameless"}]})
        with self.assertRaises(WatchError):
            save_watchlist("ledgerline", {**WATCHLIST, "platforms": {"x": False, "linkedin": False}})
        with self.assertRaises(WatchError):
            save_watchlist("ledgerline", {**WATCHLIST, "scan_time": "7am"})

    def test_dedupe_across_days(self):
        first = record_scan("ledgerline", scan([signal("1111111111111")]))
        second = record_scan("ledgerline", scan(
            [signal("1111111111111", draft="A different tip: match by amount, then by date.")],
            when="2026-12-01T12:00:00+00:00"))
        self.assertEqual((first["new"], second["new"], second["already_seen"]), (1, 0, 1))
        d = build_digest("ledgerline")
        self.assertEqual(d["reply"], [])
        self.assertEqual(d["already_seen"], 1)
        self.assertTrue(seen("ledgerline", "https://twitter.com/someone/status/1111111111111")["seen"])

    def test_missing_platform_warning_goes_first(self):
        record_scan("ledgerline", scan([signal("2222222222222")], linkedin=False))
        text = digest_markdown(build_digest("ledgerline"))
        self.assertTrue(text.startswith("⚠ LinkedIn wasn't scanned today: search only showed old posts."))
        self.assertIn("Fix: sign in to LinkedIn", text.splitlines()[0])

    def test_unreported_platform_is_a_warning_not_nothing_found(self):
        record_scan("ledgerline", scan([signal("2323232323232")], linkedin=None))
        d = build_digest("ledgerline")
        self.assertEqual(d["warnings"][0]["reason"], "not reported by this scan")

    def test_platform_off_in_watchlist_no_warning(self):
        save_watchlist("ledgerline", {**WATCHLIST, "platforms": {"x": True, "linkedin": False}})
        record_scan("ledgerline", scan([signal("2424242424242")], linkedin=None))
        self.assertEqual(build_digest("ledgerline")["warnings"], [])

    def test_post_from_unscanned_platform_rejected(self):
        with self.assertRaises(WatchError):
            record_scan("ledgerline", scan([signal("7341230934437916672", platform="linkedin")], linkedin=False))

    def test_bands_in_digest(self):
        record_scan("ledgerline", scan([
            signal("3333333333333"),
            signal("4444444444444", LOOK, draft=None),
            signal("5555555555555", LOW, draft=None)], below_threshold=4))
        d = build_digest("ledgerline")
        self.assertEqual(([p["score"]["total"] for p in d["reply"]], len(d["look"]), d["below_count"]),
                         ([95], 1, 5))
        text = digest_markdown(d)
        self.assertIn("95/100", text)
        self.assertIn("problem 35/35", text)
        self.assertIn("Drafts only", text)

    def test_guardrails_on_posts(self):
        cases = [
            {"kind": "signal", "summary": "no link given here at all"},                       # no permalink
            signal("6666666666661", summary="short"),                                          # no real summary
            signal("6666666666662", likes=40),                                                 # numbers without observed_at
            signal("6666666666663", draft="x" * 281),                                          # over X limit
            {**signal("6666666666664"), "kind": "competitor", "competitor": "Unknown Co"},     # not in watchlist
            {"permalink": "https://x.com/rival/status/6666666666665", "kind": "competitor",
             "competitor": "RivalBooks", "summary": "Launched a bank feed integration this week.",
             "reply_draft": "We do that too!"},                                                # no replies on competitor posts
            signal("6666666666666", problem=""),                                               # signal without the problem
        ]
        for post in cases:
            with self.assertRaises(WatchError, msg=str(post)[:80]):
                record_scan("ledgerline", scan([post]))

    def test_identical_reply_drafts_rejected(self):
        with self.assertRaises(WatchError):
            record_scan("ledgerline", scan([signal("7777777777771"), signal("7777777777772")]))

    def test_competitor_post_engagement_not_invented(self):
        record_scan("ledgerline", scan([{
            "permalink": "https://x.com/rivalbooks/status/8888888888888", "kind": "competitor",
            "competitor": "rivalbooks", "post_type": "launch",
            "summary": "Announced automatic bank-feed matching for small firms.",
            "so_what": "Customers will ask whether we match automatically; we suggest, they confirm."}]))
        text = digest_markdown(build_digest("ledgerline"))
        self.assertIn("- RivalBooks — launch —", text)
        self.assertIn("engagement not visible", text)

    def test_trends_have_denominators_and_flag_low_volume(self):
        record_scan("ledgerline", scan([signal("9999999999991")], topic_counts={"reconciliation": 6},
                                       when="2026-11-20T12:00:00+00:00"))
        record_scan("ledgerline", scan([signal("9999999999992", draft="Try matching by amount first.")],
                                       topic_counts={"reconciliation": 12},
                                       when="2026-11-29T12:00:00+00:00"))
        t = trends("ledgerline", 7, now=datetime(2026, 11, 30, 12, tzinfo=timezone.utc))
        row = next(r for r in t["topics"] if r["topic"] == "reconciliation")
        self.assertEqual((row["current"], row["current_scanned"], row["previous"], row["previous_scanned"]),
                         (12, 65, 6, 65))
        self.assertEqual(row["direction"], "rising")
        self.assertTrue(row["directional_only"])
        self.assertTrue(t["caveats"])

    def test_trends_without_counts_are_marked_rough(self):
        record_scan("ledgerline", scan([signal("9191919191919")]))
        t = trends("ledgerline", 7, now=datetime(2026, 11, 30, 12, tzinfo=timezone.utc))
        self.assertTrue(any("rough" in c for c in t["caveats"]))


class QuoteAndCommentTests(TempHome):
    def setUp(self):
        super().setUp()
        init_business("ledgerline", "Ledgerline (fictional)", timezone_name="America/Toronto", currency="CAD")
        save_watchlist("ledgerline", WATCHLIST)

    def test_quote_bands_and_layout(self):
        from open_gtm.watch import score_quote
        self.assertEqual(score_quote(QUOTE_HI), {"total": 90, "band": "quote"})
        self.assertEqual(score_quote(QUOTE_MID)["band"], "look")
        record_scan("ledgerline", scan([quote("5000000000001"),
                                        quote("5000000000002", QUOTE_MID, draft=None)]))
        d = build_digest("ledgerline")
        self.assertEqual((len(d["quote"]), len(d["look"])), (1, 1))
        text = digest_markdown(d)
        self.assertLess(text.index("## Quote or repost these"), text.index("## Reply to these"))
        self.assertLess(text.index("## Reply to these"), text.index("## Comments to engage with"))
        self.assertIn("Our angle: We can add how", text)
        self.assertIn("topic 30/30", text)

    def test_quote_needs_angle_and_fits_x(self):
        for bad in (quote("5100000000001", angle=""), quote("5100000000002", draft="y" * 281),
                    quote("5100000000003", breakdown={**QUOTE_HI, "topic": 31})):
            with self.assertRaises(WatchError):
                record_scan("ledgerline", scan([bad]))

    def test_comments_listed_with_their_post(self):
        record_scan("ledgerline", scan([quote("5000000000001"), comment("5000000000101")]))
        d = build_digest("ledgerline")
        self.assertEqual(len(d["comments"]), 1)
        text = digest_markdown(d)
        self.assertIn("On post: https://x.com/industryvoice/status/5000000000001", text)

    def test_comment_rules(self):
        for bad in (comment("5200000000001", parent=None),                                       # no parent
                    comment("5200000000002", parent="https://x.com/commenter/status/5200000000002"),  # parent is itself
                    comment("5200000000003",
                            parent="https://www.linkedin.com/feed/update/urn:li:activity:7341230934437916672"),  # other platform
                    comment("5200000000004", problem="")):
            with self.assertRaises(WatchError):
                record_scan("ledgerline", scan([bad]))

    def test_no_reply_drafts_in_competitor_threads(self):
        rival = {"permalink": "https://x.com/rivalbooks/status/5300000000001", "kind": "competitor",
                 "competitor": "RivalBooks", "summary": "Announced a price rise for small firms."}
        under_rival = comment("5300000000101", parent=rival["permalink"])
        with self.assertRaises(WatchError):
            record_scan("ledgerline", scan([rival, under_rival]))
        record_scan("ledgerline", scan([rival, comment("5300000000101", parent=rival["permalink"], draft=None)]))
        d = build_digest("ledgerline")
        self.assertEqual(d["comments"], [])
        self.assertEqual(len(d["competitor_thread_insight"]), 1)
        self.assertIn("insight only, no replies drafted", digest_markdown(d))

    def test_competitor_thread_detected_from_earlier_scan(self):
        rival = {"permalink": "https://x.com/rivalbooks/status/5400000000001", "kind": "competitor",
                 "competitor": "RivalBooks", "summary": "Announced a price rise for small firms."}
        record_scan("ledgerline", scan([rival]))
        with self.assertRaises(WatchError):
            record_scan("ledgerline", scan([comment("5400000000101", parent=rival["permalink"])],
                                           when="2026-12-01T12:00:00+00:00"))

    def test_quote_and_reply_drafts_must_differ(self):
        same = "Grouping by customer first clears most part-payment mismatches."
        with self.assertRaises(WatchError):
            record_scan("ledgerline", scan([quote("5500000000001", draft=same),
                                            comment("5500000000101", draft=same + "  ")]))

    def test_voices_and_daily_amount(self):
        save_watchlist("ledgerline", {**WATCHLIST, "voices": [{"name": "Accounting Weekly", "x_handle": "@acctweekly"}],
                                      "daily_amount": {"quotes": 2, "replies": 5}})
        self.assertEqual(load_watchlist("ledgerline")["voices"][0]["x_handle"], "acctweekly")
        with self.assertRaises(WatchError):
            save_watchlist("ledgerline", {**WATCHLIST, "voices": [{"name": "RivalBooks"}]})
        record_scan("ledgerline", scan([quote("5700000000001")]))
        self.assertIn("the top 2 quotes and top 5 replies", digest_markdown(build_digest("ledgerline")))

    def test_quote_fields_only_on_quotes(self):
        with self.assertRaises(WatchError):
            record_scan("ledgerline", scan([signal("5600000000001", angle="sneaky")]))


class WatchCliTests(TempHome):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_end_to_end(self):
        self.run_cli("init-business", "ledgerline", "--name", "Ledgerline (fictional)",
                     "--timezone", "America/Toronto")
        wl, sc = self.home / "w.json", self.home / "s.json"
        wl.write_text(json.dumps(WATCHLIST))
        sc.write_text(json.dumps(scan([signal("1212121212121")], linkedin=False)))
        self.assertEqual(self.run_cli("watch", "setup", str(wl))[0], 0)
        code, out, err = self.run_cli("watch", "record-scan", str(sc))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["new"], 1)
        code, out, _ = self.run_cli("watch", "digest")
        self.assertTrue(out.startswith("⚠ LinkedIn"))
        code, out, _ = self.run_cli("watch", "seen", "https://twitter.com/someone/status/1212121212121")
        self.assertTrue(json.loads(out)["seen"])
        code, _, err = self.run_cli("watch", "record-scan", str(self.home / "missing.json"))
        self.assertEqual(code, 1)
        bad = self.home / "bad.json"
        bad.write_text(json.dumps(scan([signal("1313131313131", {**GOOD, "problem": 99})])))
        code, _, err = self.run_cli("watch", "record-scan", str(bad))
        self.assertEqual(code, 1)
        self.assertIn("problem must be a number from 0 to 35", err)


if __name__ == "__main__":
    unittest.main()
