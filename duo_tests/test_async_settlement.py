import unittest
from unittest.mock import Mock
import numpy as np
from duo_run import Run

class AsyncSettlementTests(unittest.TestCase):
    def setUp(self):
        self.run=Run('侏罗纪牧场')
        self.run.started=True
        self.frames=[np.zeros((448,800,3),np.uint8) for _ in range(2)]
        for r in self.run.roles:r.entered=True
        self.run.vision.find=Mock(return_value=None)
    def test_early_return_is_not_completion(self):
        self.run.observe(self.frames,['port','battle'],1)
        self.run.observe(self.frames,['port','battle'],2.5)
        self.assertTrue(self.run.roles[0].aborted)
        self.assertFalse(self.run.roles[0].returned)
        self.assertIsNone(self.run.propose(0,self.frames,['port','battle'],3))
    def test_short_transient_port_does_not_fail(self):
        self.run.observe(self.frames,['port','battle'],1)
        self.run.observe(self.frames,['field','battle'],1.3)
        self.run.observe(self.frames,['port','battle'],4)
        self.assertEqual(self.run.roles[0].early_return_since,4)
    def test_settled_role_never_resumes_route(self):
        self.run.observe(self.frames,['settle','battle'],1)
        self.run.trail_action=Mock()
        self.assertIsNone(self.run.propose(0,self.frames,['field','battle'],2))
        self.run.trail_action.assert_not_called()
    def test_delayed_guest_settlement_is_independent(self):
        self.run.observe(self.frames,['settle','battle'],1)
        self.run.observe(self.frames,['port','battle'],2)
        self.run.observe(self.frames,['port','battle'],75)
        self.assertTrue(self.run.roles[0].returned)
        self.assertFalse(self.run.roles[1].returned)
        self.run.observe(self.frames,['port','settle'],76)
        self.run.observe(self.frames,['port','port'],77)
        self.assertTrue(all(r.returned for r in self.run.roles))
