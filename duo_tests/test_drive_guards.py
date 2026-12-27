import unittest
from unittest.mock import Mock

from duo_run import Role, drive
from duo_vision import Action


class FakeClock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now

    def wait(self, seconds):
        self.now += seconds


class DriveGuardTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.run = Mock()
        self.run.vision.key = 'fruit'
        self.run.vision.trail = None
        self.run.vision.route = [[], []]
        self.run.vision.scene.side_effect = lambda image: image
        self.run.roles = [Role(entered=True), Role(entered=True)]
        self.run.propose.return_value = None
        self.send = Mock()
        self.log = Mock()

    def drive(self, capture, stopped=lambda:False, duration=200):
        return drive(self.run, capture, self.send, stopped, self.clock.wait,
                     self.log, duration=duration, clock=self.clock)

    def test_finished_route_cannot_wait_forever_without_reward(self):
        def capture():
            self.clock.now += 20
            return ['field', 'field']
        with self.assertRaisesRegex(ValueError, '路线已结束但未确认结算'):
            self.drive(capture)
        self.send.assert_not_called()

    def test_capture_delay_counts_toward_run_deadline(self):
        def capture():
            self.clock.now += 30
            return ['room', 'room']
        with self.assertRaisesRegex(ValueError, '超过时限'):
            self.drive(capture, duration=25)
        self.run.observe.assert_not_called()
        self.send.assert_not_called()

    def test_stop_during_capture_does_not_observe_or_send(self):
        stop = [False]
        def capture():
            stop[0] = True
            return ['room', 'room']
        self.assertEqual(self.drive(capture, stopped=lambda:stop[0]), 'stopped')
        self.run.observe.assert_not_called()
        self.send.assert_not_called()

    def test_transient_return_does_not_complete_queue(self):
        for r in self.run.roles:
            r.returned = r.settled = True
        seq = iter([['port','port'], ['port','unknown'], ['port','port'], ['port','port']])
        def capture():
            self.clock.now += .4
            return next(seq)
        self.assertEqual(self.drive(capture), 'both_returned_after_settlement')
        self.assertEqual(self.run.observe.call_count, 4)
        self.send.assert_not_called()

    def test_unstable_return_is_bounded(self):
        for r in self.run.roles:
            r.returned = r.settled = True
        def capture():
            self.clock.now += 5
            return ['port', 'unknown']
        with self.assertRaisesRegex(ValueError, '未同时稳定'):
            self.drive(capture)
        self.send.assert_not_called()

    def test_missing_action_point_never_sent(self):
        self.run.propose.return_value = Action('继续副本对话', None)
        def capture():
            self.clock.now += 1
            return ['dialog','dialog']
        with self.assertRaisesRegex(ValueError, '超过时限'):
            self.drive(capture, duration=10)
        self.send.assert_not_called()
