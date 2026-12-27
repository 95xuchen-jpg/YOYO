"""Fail closed if input context changes after the last frame."""


class InputContextChanged(ValueError):
    pass


def require_input_context(*, stopped, expected, observed, hwnd, foreground):
    if stopped():
        raise InterruptedError('队列已停止')
    if expected is None or observed()!=expected:
        raise InputContextChanged('输入前窗口尺寸、位置或DPI已变化，拒绝旧坐标')
    if foreground()!=hwnd:
        raise InputContextChanged('输入前前台焦点已变化，拒绝跨窗口操作')
    if stopped():
        raise InterruptedError('队列已停止')


def retry_before_input(operation, on_retry):
    """Only retry an operation rejected before any game input was sent."""
    try:
        return operation()
    except InputContextChanged as exc:
        on_retry(str(exc))
        return False
