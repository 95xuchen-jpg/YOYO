import unittest
from unittest.mock import Mock, patch

import numpy as np

from duo_run import Run
from duo_vision import Action
from duo_windows import focus_for_input


class FruitMovementTests(unittest.TestCase):
    def setUp(self):
        self.run = Run('水果剧团')
        self.run.started = True
        self.v = self.run.vision
        self.frames = [np.zeros((448,800,3), np.uint8)]*2
        self.scenes = ['map','battle']
        self.v.coords.read = Mock()
        self.v.destination = Mock(return_value=Action('前往目标',(680,165)))

    def observe(self, pos, now):
        self.v.coords.read.return_value = pos
        self.run.observe(self.frames, self.scenes, now)

    def propose(self, now):
        return self.run.propose(0, self.frames, self.scenes, now)

    def test_stationary_host_retries_with_recorded_first_turn(self):
        self.observe((4255,7488),0)
        self.run.sent(0,self.propose(0),None,0)
        self.assertFalse(self.run.roles[0].routed)
        self.observe((4255,7488),4)
        self.assertIsNone(self.propose(4))
        self.observe((4255,7488),6)
        a = self.propose(6)
        self.assertEqual(a.name,'坐标未推进，重新寻路')
        self.run.sent(0,a,None,6)
        a, waypoint = self.propose(7)
        self.assertEqual(a.name,'途经地图路点')
        self.run.sent(0,a,waypoint,7)
        self.assertNotIn(waypoint,self.run.roles[0].intermediates)
        self.observe((5167,7667),12)
        self.assertIn(waypoint,self.run.roles[0].intermediates)
        self.assertFalse(self.run.roles[1].routed)

    def test_progress_holds_map_open_then_closes_on_arrival(self):
        self.observe((4255,7488),0)
        self.run.sent(0,self.propose(0),None,0)
        for t,pos in [(3,(5167,7667)),(6,(6003,7368)),(10,(7093,5505))]:
            self.observe(pos,t)
            self.assertIsNone(self.propose(t))
        self.observe((5205,4264),13)
        self.assertEqual(self.propose(13).name,'收起地图')

    def test_stalled_after_retries_reports_coordinates(self):
        self.observe((4255,7488),0)
        self.run.sent(0,self.propose(0),None,0)
        self.run.roles[0].walk_failures = 2
        self.observe((4255,7488),6)
        with self.assertRaisesRegex(ValueError,'主号.*4255.*5205'):
            self.propose(6)

    def test_unreadable_map_has_bounded_redraw(self):
        self.observe(None,0)
        self.v.destination.return_value = None
        self.assertEqual(self.propose(6).name,'地图未定位，重新展开')
        self.run.roles[0].map_redraws = 2
        with self.assertRaisesRegex(ValueError,'地图无法定位'):
            self.propose(6)

    @patch('duo_windows.time.sleep')
    def test_switching_windows_requires_fresh_action_frame(self, _):
        provider, window, rect = Mock(), Mock(hwnd=101), Mock()
        provider.user32.GetForegroundWindow.side_effect = [202,101,101]
        self.assertFalse(focus_for_input(provider,window,rect,lambda:False))
        self.assertTrue(focus_for_input(provider,window,rect,lambda:False))
        provider.user32.SetForegroundWindow.assert_called_once_with(101)
