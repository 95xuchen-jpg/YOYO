import unittest
from types import SimpleNamespace
from duo_phase_evidence import EvidenceBudget
from duo_session_report import summarize_checkpoint

class SessionReportTests(unittest.TestCase):
    def test_budget_retains_two_categories_per_dungeon(self):
        b=EvidenceBudget()
        self.assertTrue(b.claim('水果剧团','both_returned_after_settlement'))
        self.assertFalse(b.claim('水果剧团','both_returned_after_settlement'))
        self.assertTrue(b.claim('水果剧团','failed'))
        self.assertFalse(b.claim('水果剧团','failed_safe_return'))
    def test_budget_capped_at_twenty(self):
        b=EvidenceBudget()
        for i in range(20):self.assertTrue(b.claim(str(i),'failed'))
        self.assertFalse(b.claim('extra','failed'))
    def test_report_does_not_equate_skips_to_success(self):
        cp=SimpleNamespace(items=[{'status':s} for s in ('settled_returned','failed_safe_return','skipped_unavailable','blocked_after_failure','unconfirmed','pending')])
        r=summarize_checkpoint(cp)
        self.assertEqual(r['total'],6)
        self.assertEqual(r['settled_returned'],1)
        self.assertEqual(r['observed_attempts'],3)
        self.assertAlmostEqual(r['observed_completion_fraction'],1/3)
        self.assertFalse(r['live_acceptance_passed'])
        self.assertFalse(r['sweep_consumption_verified'])
    def test_no_attempts_has_no_rate(self):
        r=summarize_checkpoint(SimpleNamespace(items=[{'status':'pending'}]))
        self.assertIsNone(r['observed_completion_fraction'])
