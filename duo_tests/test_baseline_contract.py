import unittest
from unittest.mock import Mock
from duo_windows import validated_order, run_queue
from duo_vision import DUNGEONS


class BaselineContractTests(unittest.TestCase):
    def test_all_recorded_dungeons_are_available(self):
        self.assertEqual(len(DUNGEONS), 10)
        self.assertEqual(validated_order(tuple(DUNGEONS), 1), tuple(DUNGEONS))

    def test_invalid_rounds_fail_before_input(self):
        for count in (0, -1, 100, 1.5, True, '2'):
            with self.subTest(count=count):
                runner=Mock()
                with self.assertRaises(ValueError):
                    run_queue(['水果剧团'], count, runner, lambda:False)
                runner.assert_not_called()

    def test_invalid_tasks_fail_before_input(self):
        for names in ([], ['未知副本'], ['水果剧团','水果剧团'], '水果剧团', [None]):
            with self.subTest(names=names):
                runner=Mock()
                with self.assertRaises(ValueError):
                    run_queue(names, 1, runner, lambda:False)
                runner.assert_not_called()

    def test_upper_round_bound_preserves_order(self):
        names=['水果剧团','勇闯火焰山']
        order=validated_order(names,99)
        self.assertEqual(len(order),198)
        self.assertEqual(order,tuple(names)*99)
