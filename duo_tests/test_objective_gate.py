import unittest
from unittest.mock import Mock, patch
import numpy as np
from duo_run import Run


class ObjectiveGateTests(unittest.TestCase):
    def setUp(self):
        self.frames=[np.zeros((448,800,3),np.uint8) for _ in range(2)]

    def test_fire_requires_both_counters(self):
        run=Run('勇闯火焰山')
        run.started=True
        for r,n in zip(run.roles,run.vision.trail.party_at):
            r.entered=True
            r.index=n
        run.vision.find=Mock(side_effect=lambda im,key,**kw: (1,1) if key=='quest_finished' and im is self.frames[0] else None)
        run.observe(self.frames,['field','field'],1)
        self.assertEqual(run.counter_seen,[True,False])
        self.assertFalse(run.party_ready())
        self.assertIsNone(run.propose(0,self.frames,['field','field'],1))
        run.vision.find=Mock(return_value=(1,1))
        run.observe(self.frames,['field','field'],2)
        self.assertTrue(run.party_ready())

    def test_party_invitation_needs_both_rosters(self):
        run=Run('亚历山大帝')
        run.started=run.accepted=True
        with patch('duo_run.party_visible',side_effect=lambda im: im is self.frames[0]):
            run.observe(self.frames,['field','field'],1)
        self.assertFalse(run.in_party)
        with patch('duo_run.party_visible',side_effect=lambda im: im is self.frames[1]):
            run.observe(self.frames,['field','field'],5)
        self.assertFalse(run.in_party)
        with patch('duo_run.party_visible',return_value=True):
            run.observe(self.frames,['field','field'],6)
        self.assertTrue(run.in_party)

    def test_settlement_counts_for_that_role_only(self):
        run=Run('侏罗纪牧场')
        run.started=True
        for r in run.roles:r.entered=True
        run.vision.find=Mock(return_value=None)
        run.observe(self.frames,['settle','battle'],2)
        self.assertEqual(run.counter_seen,[True,False])
        self.assertFalse(run.kills_done)

    def test_lost_coordinate_clears_near_goal(self):
        run=Run('亚历山大帝')
        run.started=True
        r=run.roles[0]
        r.entered=r.close_to_goal=True
        run.vision.coords.read=Mock(return_value=None)
        run.observe(self.frames,['field','unknown'],1)
        self.assertFalse(r.close_to_goal)
