import unittest

from open_gtm.creators import (CreatorImportError, import_csv_text, normalize_campaign, rank,
                               results_to_csv)

HEADER = ("id,name,profile_urls,creator_location,creator_location_source,location_claims,"
          "audience_geography,audience_data_source,recent_views,rate,currency,rights_organic,"
          "rights_paid,travel_ok,remote_only,available_by,conflicts,rating_niche,rating_portfolio,"
          "rating_logistics,rating_audience,rating_performance,rating_budget_rights\n")


def creators(*rows):
    return import_csv_text(HEADER + "\n".join(rows) + "\n")


FULL = "{id},{name},https://example.invalid/{id},Brampton,bio,,Brampton:0.6;Toronto:0.2,media kit,1000;1200;900,100,CAD,yes,yes,,no,2026-12-01,,0.9,0.9,0.9,,0.8,0.9"

LOCAL = {"id": "bakery", "objective": "hybrid", "requires_on_site": True,
         "filming_locations": ["Brampton"], "target_audience_geos": ["Brampton", "Mississauga"],
         "budget_per_creator": 150, "currency": "CAD", "needs_paid_usage": False,
         "views_reference": 2000}


class CreatorTests(unittest.TestCase):
    def test_location_and_audience_independent(self):
        cs = creators(
            "near,Nearby Overseas,https://example.invalid/a,Brampton,bio,,Manila:0.7;Brampton:0.05,media kit,"
            "5000;6000;5500,100,CAD,yes,yes,,no,2026-12-01,,0.9,0.9,0.9,,,0.9")
        r = rank(cs, LOCAL)["results"][0]
        self.assertEqual(r["gates"]["location"]["status"], "pass")
        self.assertGreater(r["fits"]["asset_production"]["low"], r["fits"]["audience_distribution"]["high"])
        self.assertIn("producer", r["explanation"])

    def test_remote_only_fails_on_site_gate(self):
        cs = creators("rem,Remote Only,,,,,,,,90,CAD,yes,yes,,yes,2026-12-01,,0.9,0.9,,,,")
        r = rank(cs, {**LOCAL, "id": "salon"})["results"][0]
        self.assertEqual(r["status"], "gated_out")
        self.assertEqual(r["gates"]["location"]["status"], "fail")

    def test_low_follower_producer_eligible(self):
        cs = creators("small,Small Producer,,Austin,portfolio,,,,40;60;55,300,USD,yes,yes,,yes,2026-12-01,,0.9,1,1,,,1")
        report = rank(cs, {"id": "saas", "objective": "asset_production", "budget_per_creator": 400,
                           "currency": "USD", "needs_paid_usage": True})
        r = report["results"][0]
        self.assertEqual(r["status"], "eligible")
        self.assertGreaterEqual(r["fits"]["asset_production"]["low"], 80)

    def test_outlier_not_used_for_reach(self):
        cs = creators("viral,One Viral Clip,,Brampton,bio,,Brampton:0.8,media kit,"
                      "900000;800;700;900;750,100,CAD,yes,yes,,no,2026-12-01,,0.8,0.8,0.8,,,0.8")
        r = rank(cs, LOCAL)["results"][0]
        self.assertTrue(r["reach"]["outlier"])
        self.assertEqual(r["reach"]["typical_views"], 800)
        self.assertLess(r["ratings"]["performance"]["value"], 0.5)
        self.assertIn("typical", r["explanation"])

    def test_unknown_rights_not_paid_ready(self):
        cs = creators("nr,No Rights Info,,Brampton,bio,,Brampton:0.8,media kit,1000,100,CAD,,,,no,2026-12-01,,0.8,0.8,0.8,,,0.8")
        r = rank(cs, {**LOCAL, "needs_paid_usage": True})["results"][0]
        self.assertFalse(r["paid_amplification_ready"])
        self.assertEqual(r["gates"]["rights"]["status"], "unknown")
        self.assertEqual(r["status"], "provisional")
        self.assertIn("Not ready for paid amplification", r["explanation"])

    def test_location_conflict_exposed(self):
        cs = creators("cf,Conflicted,,Brampton,bio,Vancouver,Brampton:0.5,media kit,1000,100,CAD,yes,yes,,no,2026-12-01,,0.8,0.8,0.8,,,0.8")
        r = rank(cs, LOCAL)["results"][0]
        self.assertIn("Vancouver", r["flags"]["location_conflict"])
        self.assertEqual(r["gates"]["location"]["status"], "unknown")
        self.assertIn("disagree", r["explanation"])

    def test_missing_audience_widens_range(self):
        cs = creators("na,No Audience Data,,Brampton,bio,,,,1000,100,CAD,yes,yes,,no,2026-12-01,,0.8,0.8,0.8,0.95,,0.8")
        r = rank(cs, LOCAL)["results"][0]
        dist = r["fits"]["audience_distribution"]
        self.assertIsNone(r["ratings"]["audience"]["value"], "a rating without a data source is ignored")
        self.assertGreaterEqual(dist["high"] - dist["low"], 30)
        self.assertLess(dist["evidence_coverage"], 1)

    def test_no_confident_top_match_with_gaps(self):
        cs = creators(
            "a,Creator A,,Brampton,bio,,,,1000,100,CAD,yes,yes,,no,2026-12-01,,0.9,0.9,0.9,,,0.9",
            "b,Creator B,,Brampton,bio,,,,1000,100,CAD,yes,yes,,no,2026-12-01,,0.8,0.8,0.8,,,0.8")
        report = rank(cs, LOCAL)
        self.assertIsNone(report["confident_top_match"])
        self.assertIn("No confident top match", report["summary"])

    def test_confident_top_match_with_full_evidence(self):
        cs = creators(FULL.format(id="a", name="A"),
                      "b,B,,Brampton,bio,,Brampton:0.1,media kit,100,100,CAD,yes,yes,,no,2026-12-01,,0.3,0.3,0.3,,0.1,0.3")
        report = rank(cs, LOCAL)
        self.assertEqual(report["confident_top_match"], "a")

    def test_currency_mismatch_budget_unknown(self):
        cs = creators("usd,Priced in USD,,Brampton,bio,,,,1000,90,USD,yes,yes,,no,2026-12-01,,0.8,0.8,0.8,,,0.8")
        r = rank(cs, LOCAL)["results"][0]
        self.assertEqual(r["gates"]["budget"]["status"], "unknown")

    def test_over_budget_and_deadline_fail(self):
        cs = creators("exp,Expensive,,Brampton,bio,,,,1000,500,CAD,yes,yes,,no,2026-12-01,,0.8,0.8,0.8,,,0.8",
                      "late,Late,,Brampton,bio,,,,1000,100,CAD,yes,yes,,no,2027-03-01,,0.8,0.8,0.8,,,0.8")
        res = {r["id"]: r for r in rank(cs, {**LOCAL, "deadline": "2026-12-15"})["results"]}
        self.assertEqual(res["exp"]["gates"]["budget"]["status"], "fail")
        self.assertEqual(res["late"]["gates"]["deadline"]["status"], "fail")

    def test_weights_must_total_100(self):
        with self.assertRaises(ValueError):
            normalize_campaign({"objective": "asset_production",
                                "weights": {"asset_production": {"niche": 50}}})

    def test_import_rejects_rate_without_currency(self):
        with self.assertRaises(CreatorImportError):
            creators("x,X,,,,,,,,100,,,,,,,,,,,,,")

    def test_import_unknown_stays_none(self):
        c = creators("x,X,,,,,,,,,,,,,,,,,,,,,")[0]
        self.assertIsNone(c["rights_paid"])
        self.assertIsNone(c["audience_geography"])
        self.assertEqual(c["recent_views"], [])
        self.assertTrue(all(v is None for v in c["ratings"].values()))

    def test_csv_export(self):
        out = results_to_csv(rank(creators(FULL.format(id="a", name="A")), LOCAL))
        self.assertTrue(out.startswith("id,name,status"))
        self.assertIn("a,A,", out)


if __name__ == "__main__":
    unittest.main()
