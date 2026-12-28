import unittest
import numpy as np
from duo_run import Run
from duo_vision import Action

class EntryRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.r=Run('水果剧团')
        self.im=[np.zeros((448,800,3),np.uint8) for _ in range(2)]
        self.r.sent(0,Action('双号到齐，开始挑战'),None,1)
    def test_stable_safe_return_after_rejected_start_quarantines_both(self):
        self.r.observe(self.im,['port','port'],24)
        self.r.observe(self.im,['port','port'],26)
        self.assertFalse(self.r.started)
        self.assertTrue(all(r.aborted for r in self.r.roles))
        self.assertFalse(any(r.returned or r.settled for r in self.r.roles))
        for i in (0,1):
            self.assertIsNone(self.r.propose(i,self.im,['port','port'],27))
    def test_one_client_inside_does_not_allow_skip(self):
        self.r.observe(self.im,['field','port'],24)
        with self.assertRaisesRegex(ValueError,'入场未确认'):
            self.r.observe(self.im,['field','port'],26)
        self.assertFalse(any(r.aborted for r in self.r.roles))
    def test_safe_return_needs_stability(self):
        self.r.observe(self.im,['port','port'],24)
        self.r.observe(self.im,['unknown','port'],25)
        self.r.observe(self.im,['port','port'],26)
        self.assertFalse(any(r.aborted for r in self.r.roles))
        self.r.observe(self.im,['port','port'],27.1)
        self.assertTrue(all(r.aborted for r in self.r.roles))
    def test_start_does_not_leave_old_return_evidence(self):
        self.r.entry_return_since=0
        self.r.sent(0,Action('双号到齐，开始挑战'),None,10)
        self.assertIsNone(self.r.entry_return_since)
