import unittest
from unittest.mock import Mock
import numpy as np
from duo_geometry import resolve_viewport, ViewportUnconfirmed
from duo_input_guard import retry_before_input, InputContextChanged


class RecoveryTests(unittest.TestCase):
    def test_unconfirmed_letterbox_is_retryable_without_input(self):
        with self.assertRaises(ViewportUnconfirmed):
            resolve_viewport(np.zeros((600,800,3),np.uint8))

    def test_unsupported_size_is_not_temporary_viewport(self):
        with self.assertRaises(ValueError) as cm:
            resolve_viewport(np.zeros((225,400,3),np.uint8))
        self.assertNotIsInstance(cm.exception,ViewportUnconfirmed)

    def test_rejected_old_action_returns_false(self):
        op=Mock(side_effect=InputContextChanged('DPI变化'))
        notify=Mock()
        self.assertFalse(retry_before_input(op,notify))
        notify.assert_called_once_with('DPI变化')

    def test_unknown_input_error_is_not_retried(self):
        op=Mock(side_effect=ValueError('系统未接受完整点击'))
        notify=Mock()
        with self.assertRaises(ValueError):
            retry_before_input(op,notify)
        notify.assert_not_called()

    def test_user_stop_is_never_swallowed(self):
        with self.assertRaises(InterruptedError):
            retry_before_input(Mock(side_effect=InterruptedError()),Mock())

    def test_success_preserves_result(self):
        self.assertEqual(retry_before_input(lambda:'ok',Mock()),'ok')
