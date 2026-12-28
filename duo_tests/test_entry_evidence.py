import unittest
from unittest.mock import Mock,patch
import numpy as np
from duo_run import Run
from duo_vision import Action

class EntryEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.run=Run('水果剧团')
        self.frames=[np.zeros((448,800,3),np.uint8) for _ in range(2)]
    def test_battle_only_does_not_prove_instance(self):
        r=self.run
        r.sent(0,Action('双号到齐，开始挑战'),None,1)
        r.observe(self.frames,['battle','battle'],2)
        r.observe(self.frames,['battle','battle'],3)
        self.assertFalse(r.started)
        r.observe(self.frames,['field','battle'],4)
        r.observe(self.frames,['battle','map'],5)
        r.observe(self.frames,['battle','map'],5.5)
        self.assertTrue(r.started)
    def test_new_start_resets_evidence(self):
        self.run.entry_seen=[True,True]
        self.run.sent(0,Action('双号到齐，开始挑战'),None,5)
        self.assertEqual(self.run.entry_seen,[False,False])
    def setup_fallback(self):
        r=self.run
        r.vision.find=Mock(return_value=(460,365))
        r.vision.room_title_conflict=Mock(return_value=False)
        r.join_selected=True
        r.owner_frame=self.frames[0]
        r.owner_seen_at=5
        r.last_join=6
        return r
    def test_recent_cached_owner_can_resolve_toast(self):
        r=self.setup_fallback()
        with patch('duo_run.matching_rosters',side_effect=lambda images,owner=None:owner is not None):
            self.assertEqual(r.propose(0,self.frames,['room','room'],8).name,'双号到齐，开始挑战')
    def test_stale_owner_cannot_authorize_start(self):
        r=self.setup_fallback()
        with patch('duo_run.matching_rosters',side_effect=lambda images,owner=None:owner is not None):
            self.assertIsNone(r.propose(0,self.frames,['room','room'],16))
    def test_owner_snapshot_not_associated_with_join(self):
        r=self.setup_fallback()
        r.last_join=1
        with patch('duo_run.matching_rosters',side_effect=lambda images,owner=None:owner is not None):
            self.assertIsNone(r.propose(0,self.frames,['room','room'],8))
    def test_fresh_live_roster_does_not_require_snapshot(self):
        r=self.setup_fallback()
        r.owner_seen_at=None
        with patch('duo_run.matching_rosters',return_value=True):
            self.assertEqual(r.propose(0,self.frames,['room','room'],20).name,'双号到齐，开始挑战')
