import unittest
from unittest.mock import Mock

from duo_windows import run_queue


class QueueReceiptTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.order = ['水果剧团', '挑战十二生肖']

    def run_items(self, run_one, stopped=lambda:False, rounds=1):
        return run_queue(self.order, rounds, run_one, stopped, report=self.events.append)

    def test_completed_count_only_after_verified_return(self):
        runner = Mock(side_effect=['both_returned_after_settlement', 'stopped'])
        self.assertEqual(self.run_items(runner), 'stopped')
        self.assertEqual([e['state'] for e in self.events],
                         ['started','item_started','item_complete','item_started','stopped'])
        self.assertEqual(self.events[-1]['completed'],1)
        self.assertEqual(self.events[-1]['remaining'],1)

    def test_failed_item_retains_prior_success_and_reason(self):
        runner = Mock(side_effect=['both_returned_after_settlement', ValueError('识别失败')])
        with self.assertRaisesRegex(ValueError,'2/2'):
            self.run_items(runner)
        self.assertEqual(self.events[-1]['state'],'failed')
        self.assertEqual(self.events[-1]['completed'],1)
        self.assertEqual(self.events[-1]['reason'],'识别失败')

    def test_interrupted_item_is_not_success_or_error_when_stopped(self):
        flag = [False]
        def runner(*args):
            flag[0] = True
            raise InterruptedError('F8')
        self.assertEqual(self.run_items(runner,lambda:flag[0]),'stopped')
        self.assertEqual(self.events[-1]['completed'],0)
        self.assertEqual(self.events[-1]['state'],'stopped')

    def test_full_multi_round_receipt(self):
        runner = Mock(return_value='both_returned_after_settlement')
        self.assertEqual(self.run_items(runner,rounds=2),'queue_complete')
        self.assertEqual(self.events[-1]['completed'],4)
        self.assertEqual(self.events[-1]['remaining'],0)
        self.assertEqual(self.events[-1]['state'],'complete')

    def test_unknown_result_does_not_continue(self):
        runner = Mock(return_value='unknown')
        self.assertEqual(self.run_items(runner),'stopped')
        runner.assert_called_once()
        self.assertEqual(self.events[-1]['state'],'incomplete')
        self.assertEqual(self.events[-1]['completed'],0)
