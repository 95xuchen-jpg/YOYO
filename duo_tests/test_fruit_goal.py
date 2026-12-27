import unittest
from unittest.mock import Mock
import numpy as np
from duo_run import Run
from duo_reward import FruitRewardEvidence


class FruitGoalTests(unittest.TestCase):
    def test_fruit_unrelated_battle_does_not_advance(self):
        run=Run('水果剧团')
        run.started=True
        role=run.roles[0]
        role.entered=True
        role.position=(4255,7488)
        role.walk_goal=tuple(run.vision.route[0][0])
        frames=[np.zeros((448,800,3),np.uint8)]*2
        run.observe(frames,['battle','unknown'],1)
        self.assertFalse(role.fought)
        run.observe(frames,['field','unknown'],2)
        self.assertEqual(role.index,0)

    def test_fruit_near_target_battle_advances_route_only(self):
        run=Run('水果剧团')
        run.started=True
        role=run.roles[0]
        role.entered=True
        role.position=run.world_target(0)
        role.walk_goal=tuple(run.vision.route[0][0])
        frames=[np.zeros((448,800,3),np.uint8)]*2
        run.observe(frames,['battle','unknown'],1)
        self.assertTrue(role.fought)
        run.observe(frames,['field','unknown'],2)
        self.assertEqual(role.index,1)
        self.assertFalse(role.settled or role.returned)

    def test_receipt_requires_prior_settlement(self):
        e=FruitRewardEvidence()
        e.record('FRUIT_RECEIPT_IN_PORT',1)
        self.assertEqual(e.status,'not_observed')
        e.record('FRUIT_SETTLEMENT',2)
        e.record('FRUIT_RECEIPT_IN_PORT',3)
        self.assertEqual(e.status,'receipt_observed')

    def test_old_receipt_does_not_count(self):
        e=FruitRewardEvidence()
        e.record('FRUIT_SETTLEMENT_WITH_RECEIPT',2)
        e.record('FRUIT_RECEIPT_IN_PORT',3)
        self.assertEqual(e.status,'old_receipt_visible')

    def test_expired_receipt_does_not_count(self):
        e=FruitRewardEvidence()
        e.record('FRUIT_SETTLEMENT',1)
        e.record('FRUIT_RECEIPT_IN_PORT',17)
        self.assertEqual(e.status,'expired')

    def test_no_receipt_is_not_false_success(self):
        e=FruitRewardEvidence()
        e.record('FRUIT_SETTLEMENT',1)
        e.record('UNKNOWN',4)
        self.assertEqual(e.status,'settlement_observed')
