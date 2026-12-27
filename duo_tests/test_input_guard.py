import unittest
from duo_input_guard import require_input_context


class InputGuardTests(unittest.TestCase):
    def invoke(self, expected=((1,96),(2,120)), observed=None, foreground=10, stopped=lambda:False):
        if observed is None: observed=lambda:expected
        require_input_context(stopped=stopped,expected=expected,observed=observed,
                              hwnd=10,foreground=lambda:foreground)

    def test_matching_context(self):
        self.invoke()

    def test_resize_or_move(self):
        with self.assertRaisesRegex(ValueError,'尺寸'):
            self.invoke(observed=lambda:((3,96),(2,120)))

    def test_dpi_change(self):
        with self.assertRaisesRegex(ValueError,'DPI'):
            self.invoke(observed=lambda:((1,144),(2,120)))

    def test_other_window_foreground(self):
        with self.assertRaisesRegex(ValueError,'焦点'):
            self.invoke(foreground=11)

    def test_stop_before_input(self):
        with self.assertRaises(InterruptedError):
            self.invoke(stopped=lambda:True)

    def test_stop_during_context_check(self):
        seq=iter((False,True))
        with self.assertRaises(InterruptedError):
            self.invoke(stopped=lambda:next(seq))

    def test_missing_capture(self):
        with self.assertRaises(ValueError):
            self.invoke(expected=None)
