import json
import unittest
from datetime import date, datetime, timezone

from open_gtm.money import CurrencyMismatch, Money, end_of_local_day_utc, local_date
from open_gtm.ops import (add_task, assess_experiment, build_review, build_today, campaign_economics,
                          create_campaign, switch_currency, switch_timezone)
from open_gtm.states import CREATOR_PIPELINE, new_record, transition
from open_gtm.store import (StoreError, delete_business, export_business, init_business, load_business,
                            load_collection, save_business, save_collection, set_field)

from .helpers import TempHome


class MoneyTests(unittest.TestCase):
    def test_money_no_mixed_add(self):
        with self.assertRaises(CurrencyMismatch):
            Money.of(10, "CAD") + Money.of(10, "USD")
        self.assertEqual((Money.of("0.10", "CAD") + Money.of("0.20", "CAD")).amount, Money.of("0.30", "CAD").amount)

    def test_local_date_and_dst(self):
        late = datetime(2026, 11, 17, 3, 30, tzinfo=timezone.utc)   # 22:30 on the 16th in Toronto
        self.assertEqual(local_date(late, "America/Toronto"), date(2026, 11, 16))
        self.assertEqual(local_date(late, "Asia/Kolkata"), date(2026, 11, 17))
        # DST ends 2026-11-01 in Toronto: that local day is 25 hours long.
        end = end_of_local_day_utc(date(2026, 11, 1), "America/Toronto")
        self.assertEqual(end, datetime(2026, 11, 2, 5, 0, tzinfo=timezone.utc))


class OpsTests(TempHome):
    def setUp(self):
        super().setUp()
        init_business("demo", "Demo Bakery (fictional)", timezone_name="America/Toronto", currency="CAD")

    def test_unknown_not_zero_and_provenance_required(self):
        b = load_business("demo")
        set_field(b, "monthly_revenue", None, source_kind="user")
        self.assertIsNone(b["fields"]["monthly_revenue"]["value"])
        with self.assertRaises(StoreError):
            set_field(b, "segment", "office workers", source_kind="inference")
        set_field(b, "segment", "office workers", source_kind="inference", source_ref="weekday lunch sales")
        self.assertTrue(b["fields"]["segment"]["is_hypothesis"])

    def test_business_isolation_export_delete(self):
        init_business("other", "Other Shop (fictional)")
        c = load_collection("demo", "tasks")
        c["items"]["t1"] = {"id": "t1", "title": "only demo"}
        save_collection("demo", "tasks", c)
        self.assertEqual(load_collection("other", "tasks")["items"], {})
        bundle = export_business("demo")
        self.assertIn("t1", bundle["collections"]["tasks"]["items"])
        self.assertTrue(delete_business("demo"))
        with self.assertRaises(StoreError):
            load_business("demo")
        self.assertEqual(load_business("other")["id"], "other")
        with self.assertRaises(StoreError):
            init_business("../escape", "bad")

    def test_currency_switch_preserves_original(self):
        create_campaign("demo", {"name": "Saturday box", "goal": "20 preorders a weekend", "budget_total": 300})
        switch_currency("demo", "USD", rate="0.72", rate_date="2026-11-17")
        camp = load_collection("demo", "campaigns")["items"]["saturday-box"]
        self.assertEqual(camp["currency"], "USD")
        self.assertEqual(camp["budget_total"], 216.0)
        self.assertEqual(camp["currency_conversions"][0]["from"], {"amount": 300.0, "currency": "CAD"})
        self.assertEqual(camp["currency_conversions"][0]["rate_date"], "2026-11-17")
        with self.assertRaises(ValueError):
            switch_currency("demo", "EUR", rate="0.9", rate_date="")

    def test_timezone_switch_changes_today(self):
        add_task("demo", "Post the Saturday clip", due="2026-11-16")
        moment = datetime(2026, 11, 17, 3, 30, tzinfo=timezone.utc)
        toronto = build_today("demo", now=moment)
        self.assertEqual(toronto["date"], "2026-11-16")
        self.assertEqual(toronto["sections"]["due"][0]["overdue_days"], 0)
        switch_timezone("demo", "Asia/Kolkata")
        kolkata = build_today("demo", now=moment)
        self.assertEqual(kolkata["date"], "2026-11-17")
        self.assertEqual(kolkata["sections"]["due"][0]["overdue_days"], 1)

    def test_campaign_requires_goal_and_currency(self):
        with self.assertRaises(ValueError):
            create_campaign("demo", {"name": "No goal"})
        init_business("nocur", "No currency (fictional)")
        with self.assertRaises(ValueError):
            create_campaign("nocur", {"name": "x", "goal": "y", "budget_total": 10})

    def test_today_queue(self):
        now = datetime(2026, 11, 17, 15, 0, tzinfo=timezone.utc)
        coll = load_collection("demo", "creators")
        rec = new_record(CREATOR_PIPELINE, "c1", "owner", "found", name="Creator One (fictional)",
                         now=datetime(2026, 11, 1, tzinfo=timezone.utc))
        for to, kind in (("screened", "observation"), ("shortlisted", "observation"), ("outreach_draft", "draft")):
            transition(CREATOR_PIPELINE, rec, to, actor="owner", evidence="x", evidence_kind=kind,
                       now=datetime(2026, 11, 2, tzinfo=timezone.utc))
        transition(CREATOR_PIPELINE, rec, "contacted", actor="owner", evidence="sent", evidence_kind="sent_message",
                   now=datetime(2026, 11, 10, tzinfo=timezone.utc))
        coll["items"]["c1"] = rec
        save_collection("demo", "creators", coll)
        add_task("demo", "blocked thing", blocked_by="waiting for photos")
        q = build_today("demo", now=now)
        self.assertEqual(q["mode"], "draft-only")
        self.assertEqual(len(q["sections"]["follow_ups"]), 1)
        self.assertEqual(q["sections"]["blocked"][0]["unblock"], "waiting for photos")

    def test_experiment_directional(self):
        a = assess_experiment({"id": "e1", "minimum_observation": 30, "baseline": 4,
                               "result": {"observations": 9, "decision": "change"}})
        self.assertEqual(a["strength"], "directional")
        self.assertFalse(a["claims_significance"])
        b = assess_experiment({"id": "e2", "minimum_observation": 30, "baseline": 4,
                               "result": {"observations": 40}})
        self.assertEqual(b["strength"], "meets_minimum")
        self.assertIn("not proven", " ".join(b["notes"]))
        self.assertNotIn("significant", " ".join(a["notes"] + b["notes"]).replace("significance", ""))

    def test_no_roi_without_period(self):
        r = campaign_economics(revenue=10000, orders=None, variable_cost_per_order=None,
                               marketing_costs={"creators": 500}, currency="USD", period=None)
        self.assertIsNone(r["roi"])
        self.assertIn("period", r["missing"])
        ok = campaign_economics(revenue=1189, orders=41, variable_cost_per_order=13.2,
                                marketing_costs={"creator": 250, "ads": 300}, currency="GBP", period="2026-10")
        self.assertEqual(ok["contribution_after_marketing"], 97.8)

    def test_review_no_data(self):
        r = build_review("demo", "weekly", now=datetime(2026, 11, 17, tzinfo=timezone.utc))
        self.assertEqual(r["results_recorded"], 0)
        self.assertTrue(r["unknowns"])


if __name__ == "__main__":
    unittest.main()
