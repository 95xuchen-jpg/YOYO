import unittest
from unittest.mock import Mock, patch
import numpy as np
from duo_run import Run
from duo_vision import Action


class RoomSafetyTests(unittest.TestCase):
    def setUp(self):
        self.run=Run('水果剧团')
        self.frames=[np.zeros((448,800,3),np.uint8) for _ in range(2)]

    def test_conflicting_host_title_prevents_join(self):
        self.run.vision.host_waiting=Mock(return_value=True)
        self.run.vision.room_title_conflict=Mock(return_value=True)
        self.run.vision.room_row=Mock(return_value=(658,173))
        with self.assertRaisesRegex(ValueError,'名称'):
            self.run.propose(1,self.frames,['room','list'],1)
        self.run.vision.room_row.assert_not_called()

    def test_refresh_budget_is_bounded(self):
        self.run.vision.host_waiting=Mock(return_value=True)
        self.run.vision.room_title_conflict=Mock(return_value=False)
        self.run.vision.room_row=Mock(return_value=None)
        self.run.search_refreshes=8
        with self.assertRaisesRegex(ValueError,'搜索超时'):
            self.run.propose(1,self.frames,['room','list'],10)

    def test_elapsed_search_is_bounded(self):
        self.run.vision.host_waiting=Mock(return_value=True)
        self.run.vision.room_title_conflict=Mock(return_value=False)
        self.run.vision.room_row=Mock(return_value=None)
        self.run.search_since=2
        with self.assertRaisesRegex(ValueError,'搜索超时'):
            self.run.propose(1,self.frames,['room','list'],47)

    def test_new_room_resets_search_budget(self):
        self.run.search_since=2
        self.run.search_refreshes=8
        self.run.sent(0,Action('创建房间'),None,50)
        self.assertIsNone(self.run.search_since)
        self.assertEqual(self.run.search_refreshes,0)

    def test_refresh_count_only_after_sent(self):
        self.run.sent(1,Action('刷新房间列表'),None,5)
        self.assertEqual(self.run.search_refreshes,1)

    def test_start_requires_detected_button(self):
        self.run.join_selected=True
        self.run.vision.room_title_conflict=Mock(return_value=False)
        self.run.vision.find=Mock(side_effect=lambda im,key,*a,**kw: None if key=='host_start_label' else (2,2))
        with patch('duo_run.matching_rosters',return_value=True):
            self.assertIsNone(self.run.propose(0,self.frames,['room','room'],5))
        self.run.vision.find=Mock(return_value=(470,366))
        with patch('duo_run.matching_rosters',return_value=True):
            self.assertEqual(self.run.propose(0,self.frames,['room','room'],5).point,(470,366))
