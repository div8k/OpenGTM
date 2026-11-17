import unittest
from datetime import datetime, timezone

from open_gtm.auth import LockHeld, execute_action, grant, read_audit, revoke, run_lock
from open_gtm.store import init_business

from .helpers import CrashingAdapter, RecordingAdapter, TempHome

NOW = datetime(2026, 11, 17, 15, 0, tzinfo=timezone.utc)


def msg(key, **kw):
    return {"key": key, "capability": "messages", "summary": "follow-up", "payload": {}, **kw}


class AuthTests(TempHome):
    def setUp(self):
        super().setUp()
        init_business("demo", "Demo (fictional)", timezone_name="America/Toronto", currency="CAD")

    def grant_messages(self, per_day=10, **kw):
        return grant("demo", ["messages"], granted_by="owner", messages_per_day=per_day,
                     audience="opted-in customers", content_policy="approved templates only", **kw)

    def test_default_draft_only_blocks_send(self):
        adapter = RecordingAdapter()
        res = execute_action("demo", msg("k1"), adapter=adapter, now=NOW)
        self.assertEqual(res["status"], "blocked_unauthorized")
        self.assertEqual(adapter.calls, [])
        for cap in ("scheduling", "crm_updates"):
            r = execute_action("demo", {"key": f"x-{cap}", "capability": cap}, adapter=adapter, now=NOW)
            self.assertEqual(r["status"], "blocked_unauthorized")
        r = execute_action("demo", {"key": "spend", "capability": "ad_spend", "amount": 5, "currency": "CAD"},
                           adapter=adapter, now=NOW)
        self.assertEqual(r["status"], "blocked_unauthorized")
        self.assertEqual(adapter.calls, [])

    def test_drafting_always_allowed(self):
        res = execute_action("demo", {"key": "d1", "capability": "drafting"}, now=NOW)
        self.assertEqual(res["status"], "drafted")

    def test_retry_no_duplicate(self):
        self.grant_messages()
        adapter = RecordingAdapter()
        first = execute_action("demo", msg("send-1"), adapter=adapter, now=NOW)
        second = execute_action("demo", msg("send-1"), adapter=adapter, now=NOW)
        self.assertEqual(first["status"], "executed")
        self.assertEqual(second["status"], "duplicate_skipped")
        self.assertEqual(adapter.calls, ["send-1"])

    def test_in_flight_not_resent(self):
        self.grant_messages()
        with self.assertRaises(KeyboardInterrupt):
            execute_action("demo", msg("crash-1"), adapter=CrashingAdapter(), now=NOW)
        adapter = RecordingAdapter()
        res = execute_action("demo", msg("crash-1"), adapter=adapter, now=NOW)
        self.assertEqual(res["status"], "needs_review_in_flight")
        self.assertEqual(adapter.calls, [])

    def test_failed_send_retry_limit(self):
        self.grant_messages()
        bad = RecordingAdapter(fail=True)
        for _ in range(3):
            self.assertEqual(execute_action("demo", msg("f1"), adapter=bad, now=NOW)["status"], "failed")
        self.assertEqual(execute_action("demo", msg("f1"), adapter=bad, now=NOW)["status"],
                         "retry_limit_reached")
        self.assertEqual(len(bad.calls), 3)

    def test_spend_cap_pauses(self):
        grant("demo", ["ad_spend"], granted_by="owner", spend_cap=100, currency="CAD")
        adapter = RecordingAdapter()
        ok = execute_action("demo", {"key": "s1", "capability": "ad_spend", "amount": 80, "currency": "CAD"},
                            adapter=adapter, now=NOW)
        over = execute_action("demo", {"key": "s2", "capability": "ad_spend", "amount": 30, "currency": "CAD"},
                              adapter=adapter, now=NOW)
        self.assertEqual(ok["status"], "executed")
        self.assertEqual(over["status"], "paused_spend_cap")
        self.assertEqual(adapter.calls, ["s1"])
        self.assertIn("cap", over["reason"])
        events = [e for e in read_audit("demo") if e["event"] == "action"]
        self.assertEqual(events[-1]["detail"]["status"], "paused_spend_cap")

    def test_spend_currency_mismatch(self):
        grant("demo", ["ad_spend"], granted_by="owner", spend_cap=100, currency="CAD")
        res = execute_action("demo", {"key": "s1", "capability": "ad_spend", "amount": 10, "currency": "USD"},
                             adapter=RecordingAdapter(), now=NOW)
        self.assertEqual(res["status"], "blocked_currency_mismatch")

    def test_revoke_stops_actions_keeps_drafts(self):
        self.grant_messages()
        adapter = RecordingAdapter()
        execute_action("demo", {"key": "draft-1", "capability": "drafting"}, now=NOW)
        revoke("demo", revoked_by="owner")
        res = execute_action("demo", msg("after-revoke"), adapter=adapter, now=NOW)
        self.assertEqual(res["status"], "blocked_revoked")
        self.assertEqual(adapter.calls, [])
        self.assertEqual(execute_action("demo", {"key": "draft-2", "capability": "drafting"}, now=NOW)["status"],
                         "drafted")
        self.assertTrue(any(e["event"] == "authorization_revoked" for e in read_audit("demo")))

    def test_expired_blocks(self):
        self.grant_messages(expires_at="2026-11-01T00:00:00+00:00")
        res = execute_action("demo", msg("late"), adapter=RecordingAdapter(), now=NOW)
        self.assertEqual(res["status"], "blocked_expired")

    def test_volume_cap_per_local_day(self):
        self.grant_messages(per_day=2)
        adapter = RecordingAdapter()
        statuses = [execute_action("demo", msg(f"m{i}"), adapter=adapter, now=NOW)["status"] for i in range(3)]
        self.assertEqual(statuses, ["executed", "executed", "paused_volume_cap"])

    def test_not_configured_without_adapter(self):
        self.grant_messages()
        res = execute_action("demo", msg("nc"), now=NOW)
        self.assertEqual(res["status"], "not_configured")
        self.assertIn("connector", res["reason"])

    def test_dry_run_no_execute(self):
        self.grant_messages()
        adapter = RecordingAdapter()
        res = execute_action("demo", msg("dr"), adapter=adapter, dry_run=True, now=NOW)
        self.assertEqual(res["status"], "dry_run")
        self.assertEqual(adapter.calls, [])
        self.assertEqual(execute_action("demo", msg("dr"), adapter=adapter, now=NOW)["status"], "executed")

    def test_grant_requires_limits(self):
        with self.assertRaises(ValueError):
            grant("demo", ["ad_spend"], granted_by="owner")
        with self.assertRaises(ValueError):
            grant("demo", ["messages"], granted_by="owner")
        with self.assertRaises(ValueError):
            grant("demo", ["messages"], granted_by="", messages_per_day=5, audience="a", content_policy="b")

    def test_lock_prevents_overlap(self):
        with run_lock("demo", "x"):
            with self.assertRaises(LockHeld):
                with run_lock("demo", "x"):
                    pass
        with run_lock("demo", "x"):
            pass


if __name__ == "__main__":
    unittest.main()
