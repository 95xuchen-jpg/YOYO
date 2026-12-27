import unittest
from unittest.mock import Mock, patch

import numpy as np

from duo_run import Run
from duo_vision import Action


class LobbyEntryTests(unittest.TestCase):
    def setUp(self):
        self.run = Run('水果剧团')
        self.frames = [np.zeros((448, 800, 3), np.uint8) for _ in range(2)]

    def click_start(self, now=1):
        self.run.sent(0, Action('双号到齐，开始挑战'), None, now)

    def test_click_is_not_entry_and_partial_entry_blocks_all_actions(self):
        self.click_start()
        self.assertFalse(self.run.started)
        self.run.observe(self.frames, ['field', 'room'], 4)
        self.assertFalse(self.run.started)
        for i in (0, 1):
            self.assertIsNone(self.run.propose(i, self.frames, ['field', 'room'], 4))
        self.run.observe(self.frames, ['field', 'field'], 5)
        self.assertFalse(self.run.started)
        self.run.observe(self.frames, ['field', 'field'], 5.5)
        self.assertTrue(self.run.started)
        self.assertTrue(all(r.entered for r in self.run.roles))

    def test_both_still_in_room_allows_retry_after_grace_period(self):
        self.click_start()
        self.run.observe(self.frames, ['room', 'room'], 5)
        self.assertIsNotNone(self.run.start_sent_at)
        self.run.observe(self.frames, ['room', 'room'], 10)
        self.assertIsNone(self.run.start_sent_at)
        self.assertFalse(self.run.started)
        self.assertEqual(self.run.start_attempts, 1)

    def test_partial_entry_never_restarts_and_has_bounded_timeout(self):
        self.click_start()
        self.run.observe(self.frames, ['field', 'room'], 5)
        self.run.observe(self.frames, ['room', 'room'], 12)
        self.assertIsNotNone(self.run.start_sent_at)
        with self.assertRaisesRegex(ValueError, '双端入场未确认'):
            self.run.observe(self.frames, ['field', 'unknown'], 26)
        self.assertFalse(self.run.started)

    def test_host_recreate_invalidates_previous_guest_evidence(self):
        self.run.host_created = True
        self.run.public_confirmed = True
        self.run.join_selected = True
        self.run.join_attempts = 3
        self.run.owner_frame = self.frames[0]
        self.run.observe(self.frames, ['detail', 'list'], 10)
        self.assertFalse(self.run.host_created or self.run.public_confirmed or self.run.join_selected)
        self.assertIsNone(self.run.owner_frame)
        self.assertEqual(self.run.join_attempts, 0)

    def test_retry_requires_roster_verification_and_is_bounded(self):
        self.run.join_selected = True
        self.run.vision.find = Mock(return_value=(1, 1))
        with patch('duo_run.matching_rosters', return_value=False):
            self.assertIsNone(self.run.propose(0, self.frames, ['room', 'room'], 10))
        with patch('duo_run.matching_rosters', return_value=True):
            self.run.start_attempts = 3
            with self.assertRaisesRegex(ValueError, '三次开始挑战'):
                self.run.propose(0, self.frames, ['room', 'room'], 10)

    def test_transient_double_entry_does_not_unlock_routing(self):
        self.click_start()
        self.run.observe(self.frames, ['field', 'field'], 3)
        self.run.observe(self.frames, ['field', 'unknown'], 3.2)
        self.run.observe(self.frames, ['field', 'field'], 4)
        self.assertFalse(self.run.started)
        self.run.observe(self.frames, ['field', 'field'], 4.5)
        self.assertTrue(self.run.started)

    def test_reward_without_visible_button_never_clicks(self):
        self.run.started = True
        self.run.roles[0].entered = self.run.roles[0].settled = True
        self.run.vision.find = Mock(return_value=None)
        self.assertIsNone(self.run.propose(0, self.frames, ['settle', 'battle'], 5))
        self.run.vision.find = Mock(return_value=(600, 330))
        self.assertEqual(self.run.propose(0, self.frames, ['settle', 'battle'], 5).point, (600, 330))
