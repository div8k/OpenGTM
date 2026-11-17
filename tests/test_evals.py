import importlib
import json
import unittest

from .helpers import REPO


class EvalFixtureTests(unittest.TestCase):
    def test_scenarios_reference_existing_tests(self):
        data = json.loads((REPO / "evals" / "scenarios.json").read_text(encoding="utf-8"))
        scenarios = data["scenarios"]
        self.assertGreaterEqual(len(scenarios), 30)
        for s in scenarios:
            for ref in s["tests"]:
                module, cls, method = ref.rsplit(".", 2)
                mod = importlib.import_module(module)
                self.assertTrue(hasattr(getattr(mod, cls), method), f"{s['id']}: missing {ref}")
            if s["check"] in ("deterministic", "both"):
                self.assertTrue(s["tests"], f"{s['id']} needs tests")


if __name__ == "__main__":
    unittest.main()
