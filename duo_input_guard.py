"""Fail closed if input context changes after the last frame."""


def require_input_context(*, stopped, expected, observed, hwnd, foreground):
    if stopped():
        raise InterruptedError('队列已停止')
    if expected is None or observed()!=expected:
        raise ValueError('输入前窗口尺寸、位置或DPI已变化，拒绝旧坐标')
    if foreground()!=hwnd:
        raise ValueError('输入前前台焦点已变化，拒绝跨窗口操作')
    if stopped():
        raise InterruptedError('队列已停止')
