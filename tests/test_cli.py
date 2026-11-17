import contextlib
import io
import json
import unittest

from open_gtm.cli import main

from .helpers import REPO, TempHome

CSV = ("id,name,creator_location,creator_location_source,audience_geography,audience_data_source,"
       "recent_views,rate,currency,rights_organic,rights_paid,remote_only,available_by,"
       "rating_niche,rating_portfolio,rating_logistics,rating_budget_rights\n"
       "a,Creator A (fictional),Brampton,bio,Brampton:0.6,media kit,900;1100;1000,100,CAD,yes,yes,no,"
       "2026-12-01,0.9,0.9,0.9,0.9\n")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTests(TempHome):
    def test_end_to_end(self):
        code, out, _ = run("init-business", "demo", "--name", "Demo (fictional)", "--timezone",
                           "America/Toronto", "--currency", "CAD")
        self.assertEqual(code, 0)
        csv_path = self.home / "c.csv"
        csv_path.write_text(CSV)
        self.assertEqual(run("creators", "import", str(csv_path))[0], 0)
        camp = self.home / "camp.json"
        camp.write_text(json.dumps({"id": "t", "objective": "asset_production", "requires_on_site": True,
                                    "filming_locations": ["Brampton"], "budget_per_creator": 150,
                                    "currency": "CAD"}))
        code, out, _ = run("creators", "rank", "--campaign", str(camp))
        self.assertEqual(json.loads(out)["results"][0]["status"], "eligible")
        code, out, _ = run("creators", "rank", "--campaign", str(camp), "--csv")
        self.assertTrue(out.startswith("id,name,status"))
        code, _, err = run("creator-state", "move", "a", "--to", "screened", "--evidence", "x")
        self.assertEqual(code, 0, err)
        action = self.home / "a.json"
        action.write_text(json.dumps({"key": "k", "capability": "messages", "summary": "hi"}))
        code, out, _ = run("action", str(action))
        self.assertEqual((code, json.loads(out)["status"]), (2, "blocked_unauthorized"))
        code, out, _ = run("today", "--dry-run")
        self.assertEqual(json.loads(out)["mode"], "draft-only")
        code, out, _ = run("business", "delete")
        self.assertEqual(code, 1)  # needs --yes
        self.assertEqual(run("business", "delete", "--yes")[0], 0)

    def test_validate_and_status(self):
        code, out, _ = run("validate", "--repo", str(REPO))
        self.assertEqual(code, 0, out)
        code, out, _ = run("status")
        self.assertEqual(json.loads(out)["integrations"]["action_adapters"], [])

    def test_research_search_and_not_configured(self):
        db = str(self.home / "c.db")
        code, out, _ = run("research", "search", "local bakery creator campaign", "--db", db)
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["results"])
        code, out, _ = run("research", "discover", "--query", "bakery", "--db", db)
        self.assertEqual((code, json.loads(out)["status"]), (3, "not_configured"))
        code, out, _ = run("research", "coverage", "--db", db)
        self.assertEqual(json.loads(out)["seed_register"]["excerpt_reviewed_pages"], 46)

    def test_bad_input_errors_cleanly(self):
        run("init-business", "demo", "--name", "Demo (fictional)")
        code, _, err = run("init-business", "demo", "--name", "again")
        self.assertEqual(code, 1)
        self.assertIn("already exists", err)


if __name__ == "__main__":
    unittest.main()
