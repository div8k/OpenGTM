import unittest

from open_gtm.states import CREATOR_PIPELINE, SALES_PIPELINE, TransitionError, new_record, transition


def walk(rec, pipe, steps):
    for to, kind in steps:
        transition(pipe, rec, to, actor="owner", evidence=f"evidence for {to}", evidence_kind=kind)


class StateTests(unittest.TestCase):
    def setUp(self):
        self.rec = new_record(CREATOR_PIPELINE, "c1", "owner", "found in public search")
        walk(self.rec, CREATOR_PIPELINE, [("screened", "observation"), ("shortlisted", "observation"),
                                          ("outreach_draft", "draft")])

    def test_draft_cannot_mark_contacted(self):
        with self.assertRaises(TransitionError) as ctx:
            transition(CREATOR_PIPELINE, self.rec, "contacted", actor="claude",
                       evidence="drafted the invitation", evidence_kind="draft")
        self.assertIn("draft is not proof", str(ctx.exception))
        self.assertEqual(self.rec["state"], "outreach_draft")

    def test_transition_records_actor_evidence(self):
        transition(CREATOR_PIPELINE, self.rec, "contacted", actor="owner", evidence="sent from Instagram DM",
                   evidence_kind="user_confirmed", next_task="follow up on 2026-11-21")
        last = self.rec["history"][-1]
        self.assertEqual((last["from"], last["to"], last["actor"]), ("outreach_draft", "contacted", "owner"))
        self.assertTrue(last["at"])
        self.assertEqual(last["next_task"], "follow up on 2026-11-21")

    def test_pause_and_resume(self):
        transition(CREATOR_PIPELINE, self.rec, "paused", actor="owner", evidence="owner on holiday",
                   evidence_kind="user_confirmed")
        with self.assertRaises(TransitionError):
            transition(CREATOR_PIPELINE, self.rec, "contacted", actor="owner", evidence="x",
                       evidence_kind="user_confirmed")
        transition(CREATOR_PIPELINE, self.rec, "outreach_draft", actor="owner", evidence="back",
                   evidence_kind="observation")
        self.assertEqual(self.rec["state"], "outreach_draft")

    def test_invalid_transition_and_missing_actor(self):
        with self.assertRaises(TransitionError):
            transition(CREATOR_PIPELINE, self.rec, "published", actor="owner", evidence="x",
                       evidence_kind="published_link")
        with self.assertRaises(TransitionError):
            transition(CREATOR_PIPELINE, self.rec, "declined", actor="", evidence="x",
                       evidence_kind="observation")

    def test_full_creator_path_and_revision_loop(self):
        walk(self.rec, CREATOR_PIPELINE, [
            ("contacted", "sent_message"), ("replied", "observation"), ("terms_proposed", "observation"),
            ("approved", "user_confirmed"), ("contracted", "signed_agreement"), ("production", "observation"),
            ("delivered", "delivery_received"), ("revisions", "observation"), ("delivered", "delivery_received"),
            ("accepted", "user_confirmed"), ("measured", "metrics_export"), ("archive", "observation")])
        self.assertEqual(self.rec["state"], "archive")

    def test_sales_won_requires_evidence(self):
        rec = new_record(SALES_PIPELINE, "p1", "owner", "researched")
        walk(rec, SALES_PIPELINE, [("qualified", "observation"), ("outreach_draft", "draft"),
                                   ("contacted", "sent_message"), ("replied", "observation"),
                                   ("meeting", "observation"), ("opportunity", "observation"),
                                   ("proposal", "observation")])
        with self.assertRaises(TransitionError):
            transition(SALES_PIPELINE, rec, "won", actor="owner", evidence="looks likely",
                       evidence_kind="observation")
        transition(SALES_PIPELINE, rec, "won", actor="owner", evidence="signed order form",
                   evidence_kind="signed_agreement")
        self.assertEqual(rec["state"], "won")


if __name__ == "__main__":
    unittest.main()
