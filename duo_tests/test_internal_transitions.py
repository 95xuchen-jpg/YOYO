import unittest
from unittest.mock import Mock
from duo_run import Role, drive, matching_action, INTERNAL_ACTIONS, Run
from duo_vision import Action
import numpy as np

class InternalTransitionTests(unittest.TestCase):
    def test_every_internal_transition_accepts_no_click(self):
        for name in INTERNAL_ACTIONS:
            with self.subTest(name=name):
                self.assertTrue(matching_action(Action(name),Action(name),2,2))
                self.assertTrue(matching_action(Action(name,None),Action(name,None),2,2))
                self.assertFalse(matching_action(Action(name),Action(name),2,3))
                self.assertFalse(matching_action(Action(name),Action(name,(30,30)),2,2))

    def test_real_input_still_requires_point(self):
        self.assertFalse(matching_action(Action('创建房间'),Action('创建房间'),None,None))
        self.assertTrue(matching_action(Action('创建房间',(601,399)),Action('创建房间',(604,400)),None,None))
        self.assertFalse(matching_action(Action('创建房间',(601,399)),Action('创建房间',(620,400)),None,None))

    def test_driver_actually_commits_pointless_transition_without_mouse(self):
        for name in INTERNAL_ACTIONS:
            with self.subTest(name=name):
                r=Mock()
                r.vision.key='fruit'
                r.vision.trail=None
                r.vision.route=[[(1,2)],[(3,4)]]
                r.vision.scene.side_effect=lambda im:im
                r.roles=[Role(entered=True),Role(entered=True)]
                r.propose.return_value=(Action(name),0)
                send=Mock()
                time=[1.]
                def capture():
                    time[0]+=.4
                    return ['field','field']
                def stop():
                    return r.sent.called
                self.assertEqual(drive(r,capture,send,stop,lambda _:None,Mock(),duration=5,clock=lambda:time[0]),'stopped')
                r.sent.assert_called_once()
                self.assertEqual(r.sent.call_args.args[1].name,name)
                send.assert_not_called()

    def test_guest_can_exit_detail_after_prior_skip(self):
        r=Run('水果剧团')
        r.vision.find=Mock(return_value=(669,75))
        frames=[np.zeros((448,800,3),np.uint8)]*2
        action=r.propose(1,frames,['catalog','other_detail'],5)
        self.assertEqual(action.name,'返回副本目录')
        self.assertEqual(action.point,(669,75))
        r.join_selected=True
        self.assertIsNone(r.propose(1,frames,['catalog','other_detail'],6))
