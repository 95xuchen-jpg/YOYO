"""Windows desktop adapter for the recorded daily dungeons."""
import ctypes
import json
import os
from pathlib import Path
import threading
import time
from uuid import uuid4
from ctypes import wintypes

import cv2
import numpy as np
from mss import mss
from mss.exception import ScreenShotError
from duo_capture import crop_pair, capture_box, CaptureUnavailable, capture_fresh
from duo_diagnostics import failure_record, save_failure
from duo_phase_evidence import PhaseEvidence, EvidenceBudget

from duo_run import Run, drive, EntryUnavailable, RunStalled
from duo_safe_recovery import confirm_safe_return
from duo_checkpoint import QueueCheckpoint, safe_preentry_skip
from duo_session_report import write_report
from duo_vision import DUNGEONS
from duo_geometry import supported_shape, resolve_viewport, normalize, ViewportUnconfirmed
from duo_input_guard import require_input_context, retry_before_input, InputContextChanged
from duo_policy import input_lease, validate_game_action
from fruit_actions import click_client
from windows_provider import WindowsClientProvider


def paired_bounds(work, sizes, insets):
    """Fit two window frames inside one monitor, preserving each client aspect ratio."""
    left, top, right, bottom = work
    width, height = right-left, bottom-top
    gap = 8
    scale = min(1., (width-gap-sum(w for w,h in insets))/sum(w for w,h in sizes),
                min((height-extra_h)/h for (_,h),(_,extra_h) in zip(sizes,insets)))
    if any(int(h*scale) < 300 for _,h in sizes):
        return None
    frames = [(int(w*scale)+dw, int(h*scale)+dh)
              for (w,h),(dw,dh) in zip(sizes,insets)]
    x = left+(width-gap-sum(w for w,h in frames))//2
    positions = []
    for w,h in frames:
        positions.append((x, top+(height-h)//2, w, h))
        x += w+gap
    return positions


def arrange_overlap(p, windows):
    user = p.user32
    rects = [p.client_rect(w.hwnd) for w in windows]
    if not all(rects) or any(user.IsIconic(w.hwnd) for w in windows):
        return False
    outer = []
    user.GetWindowRect.argtypes = [wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
    for w in windows:
        box = wintypes.RECT()
        if not user.GetWindowRect(w.hwnd,ctypes.byref(box)):
            return False
        outer.append(box)
    def covers(box, client):
        return (box.left < client.x+client.width and box.right > client.x and
                box.top < client.y+client.height and box.bottom > client.y)
    if not (covers(outer[0],rects[1]) or covers(outer[1],rects[0])):
        return False
    class MonitorInfo(ctypes.Structure):
        _fields_ = [('size',wintypes.DWORD),('monitor',wintypes.RECT),
                    ('work',wintypes.RECT),('flags',wintypes.DWORD)]
    user.MonitorFromWindow.argtypes = [wintypes.HWND,wintypes.DWORD]
    user.MonitorFromWindow.restype = wintypes.HANDLE
    user.GetMonitorInfoW.argtypes = [wintypes.HANDLE,ctypes.POINTER(MonitorInfo)]
    monitor = user.MonitorFromWindow(windows[0].hwnd,2)
    info = MonitorInfo()
    info.size = ctypes.sizeof(info)
    if not user.GetMonitorInfoW(monitor,ctypes.byref(info)):
        return False
    work = info.work
    sizes = [(r.width,r.height) for r in rects]
    insets = [(b.right-b.left-r.width,b.bottom-b.top-r.height) for b,r in zip(outer,rects)]
    positions = paired_bounds((work.left,work.top,work.right,work.bottom),sizes,insets)
    if not positions:
        raise ValueError('工作区放不下两个游戏窗口，请调整窗口大小。')
    user.SetWindowPos.argtypes = [wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,
                                  ctypes.c_int,ctypes.c_int,wintypes.UINT]
    for w,bounds in zip(windows,positions):
        if p.identity(w.hwnd)!=w or not user.SetWindowPos(w.hwnd,None,*bounds,0x14):
            raise ValueError('游戏窗口自动并排失败，请手动将两窗分开。')
    return True


def focus_for_input(provider, window, rect, stopped):
    """Activate first, then let the caller recapture before using any game control."""
    user = provider.user32
    user.GetForegroundWindow.restype = wintypes.HWND
    if user.GetForegroundWindow() == window.hwnd:
        return True
    if stopped():
        raise InterruptedError('本轮已停止')
    user.SetForegroundWindow.argtypes = [wintypes.HWND]
    user.SetForegroundWindow(window.hwnd)
    time.sleep(.08)
    if user.GetForegroundWindow() != window.hwnd:
        # Windows can decline a foreground request. Only activate via a real
        # non-client caption; the title, account and client rectangle are rechecked.
        x, y = rect.x+rect.width//2, rect.y-12
        user.SendMessageTimeoutW.argtypes = [wintypes.HWND,wintypes.UINT,wintypes.WPARAM,
                                            wintypes.LPARAM,wintypes.UINT,wintypes.UINT,
                                            ctypes.POINTER(ctypes.c_size_t)]
        hit = ctypes.c_size_t()
        pt = ((y & 65535)<<16) | (x & 65535)
        ok = user.SendMessageTimeoutW(window.hwnd, 0x84, 0, pt, 2, 150, ctypes.byref(hit))
        if not ok or hit.value != 2 or stopped():
            raise ValueError('未能激活游戏窗口，请使用带标题栏的窗口模式。')
        def caption_guard():
            if stopped():
                raise InterruptedError('本轮已停止')
        click_client(provider, window, rect, (400, -12*448/rect.height),before_send=caption_guard)
        time.sleep(.1)
        if user.GetForegroundWindow() != window.hwnd:
            raise ValueError('游戏窗口未取得前台焦点，请检查是否有弹窗。')
    return False


def play(dungeons, rounds, windows, stop, emit, *, on_status=None):
    validated_order(dungeons,rounds)
    with input_lease():
        return _play(dungeons,rounds,windows,stop,emit,on_status=on_status)


def _play(dungeons, rounds, windows, stop, emit, *, on_status=None):
    if len(windows)!=2 or len({w.hwnd for w in windows})!=2 or len({w.pid for w in windows})!=2:
        raise ValueError('请选择两个不同游戏进程的窗口')
    p=WindowsClientProvider()
    user=p.user32
    user.IsIconic.argtypes = [wintypes.HWND]
    user.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    user.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    user.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    for w in windows:
        if p.bind(w.hwnd) != w:
            raise ValueError('选中的游戏窗口已变化')
    def stopped():
        if user.GetAsyncKeyState(0x77) & 0x8001:
            stop.set()
        return stop.is_set()

    def layout():
        result = []
        for label, w in zip(('主号', '副号'), windows):
            if p.identity(w.hwnd) != w:
                raise ValueError(label+'游戏窗口已关闭或绑定已变化，请重新选择。')
            rect = p.client_rect(w.hwnd)
            if not rect or user.IsIconic(w.hwnd):
                return None, label+'游戏窗口已最小化'
            if not supported_shape(rect.width,rect.height):
                raise ValueError(label+'客户区尺寸或宽高比不受支持（建议16:9）')
            dpi = p.visible_dpi(w.hwnd, rect)
            if not dpi:
                return None, label+'游戏画面被遮挡或未完整显示'
            result.append((rect,dpi))
        return result, ''

    folder=Path.home()/'YOYO_Logs'
    folder.mkdir(parents=True,exist_ok=True)
    path=folder / f'duo-{time.strftime("%Y%m%d-%H%M%S")}-{os.getpid()}-{uuid4().hex[:10]}.jsonl'
    emit('日志：'+str(path))
    with mss() as desktop, path.open('x',encoding='utf8',buffering=1) as out:
        def log(i,event,step):
            out.write(json.dumps(dict(time=time.strftime('%H:%M:%S'),role=i,event=event,
                                      step=step,dungeon=dungeon),ensure_ascii=False)+'\n')
            emit(event if i<0 else f'{dungeon} · {"主号" if i==0 else "副号"} · {event} · 路线 {step}')
        captured = None
        viewports = None
        last_layout = None
        last_images = None
        captured_at = None
        evidence_budget = EvidenceBudget()
        def capture():
            nonlocal captured, viewports, last_images, last_layout, captured_at
            captured = viewports = captured_at = None
            deadline = time.monotonic()+15
            notice = ''
            arranged = False
            while not stopped():
                rects, reason = layout()
                if rects:
                    snapshot = rects
                    rects = [r for r,dpi in snapshot]
                    sample_at=time.monotonic()
                    try:
                        box=capture_box(rects)
                        raw=crop_pair(desktop.grab(box),box,rects)
                    except (ScreenShotError,CaptureUnavailable) as exc:
                        raw=None
                        reason='截图暂不可用：'+str(exc)
                    if raw is not None and layout()[0] == snapshot:
                        images, views = [], []
                        for i,crop in enumerate(raw):
                            try:
                                view=resolve_viewport(crop)
                            except ViewportUnconfirmed as exc:
                                reason=('主号' if i==0 else '副号')+'：'+str(exc)
                                last_images=[im.copy() for im in raw]
                                break
                            views.append(view)
                            images.append(normalize(crop,view))
                        else:
                            signature = tuple((r.width,r.height,dpi,v) for (r,dpi),v in zip(snapshot,views))
                            if signature != last_layout:
                                for i,((r,dpi),v) in enumerate(zip(snapshot,views)):
                                    log(i,f'客户区 {r.width}×{r.height} · DPI {dpi} · 有效区 {v.width}×{v.height} +({v.x},{v.y})',0)
                                last_layout = signature
                            captured, viewports = snapshot, views
                            captured_at = sample_at
                            last_images = images
                            return images
                    elif raw is not None:
                        reason = '窗口位置正在变化'
                captured = viewports = None
                if not arranged and arrange_overlap(p, windows):
                    arranged = True
                    log(-1, '已将相互遮挡的两扇游戏窗口并排，正在重新识别', 0)
                    stop.wait(.35)
                    continue
                if reason != notice:
                    log(-1, reason+'，等待画面稳定', 0)
                    notice = reason
                if time.monotonic() >= deadline:
                    raise ValueError(reason+'，请将两个窗口并排显示后重新开始。')
                stop.wait(.2)
            raise InterruptedError('本轮已停止')
        def send(i,action):
            validate_game_action(action)
            if stopped():
                raise InterruptedError('本轮已停止')
            if not captured or not viewports or not capture_fresh(captured_at,time.monotonic()) or layout()[0] != captured:
                return False
            w, (rect,dpi) = windows[i], captured[i]
            if not focus_for_input(p,w,rect,stopped):
                return False
            def guard():
                if not capture_fresh(captured_at,time.monotonic()):
                    raise InputContextChanged('本次截图已过期，拒绝旧动作')
                require_input_context(stopped=stopped, expected=captured,
                                      observed=lambda:layout()[0], hwnd=w.hwnd,
                                      foreground=user.GetForegroundWindow)
            def retry_notice(reason):
                log(i,'取消旧动作，重新取图：'+reason,0)
            if retry_before_input(lambda:(guard(),True)[1],retry_notice) is False:
                return False
            def check_swipe():
                guard()
            swipes={'解除游戏省电模式':(322,492,224),'向后翻副本目录':(613,261,268),'向前翻副本目录':(240,592,268)}
            if action.name in swipes:
                swipe(user,w,rect,check_swipe,stopped,*swipes[action.name],viewport=viewports[i])
                return
            return retry_before_input(lambda:click_client(p,w,rect,viewports[i].client_normalized(action.point,rect),before_send=guard),retry_notice)
        def run_one(name,index,total):
            nonlocal dungeon, last_images
            dungeon=name
            last_images = None
            run=Run(name)
            trace=PhaseEvidence(path.with_name(f'{path.stem}-{index}-evidence'),index,name)
            def save_trace(outcome):
                if not evidence_budget.claim(name,outcome):
                    return
                try:
                    trace.save(outcome)
                except Exception as exc:
                    log(-1,'阶段证据保存失败：'+str(exc),0)
            log(-1,f'开始队列 {index}/{total} · {name}',0)
            try:
                result=drive(run,capture,send,stopped,stop.wait,log,on_observation=trace.observe)
            except Exception as exc:
                if isinstance(exc, InterruptedError) and stopped():
                    log(-1,'用户停止，保留本轮未完成状态',0)
                    save_trace('stopped')
                    return 'stopped'
                if isinstance(exc,EntryUnavailable) and not stopped() and last_images is not None:
                    scenes=[run.vision.scene(im) for im in last_images]
                    if safe_preentry_skip(run,scenes):
                        log(-1,'安全跳过未入场副本：'+str(exc),0)
                        save_trace('skipped_unavailable')
                        return 'skipped_unavailable'
                if isinstance(exc,RunStalled) and not stopped():
                    log(-1,'流程超时，尝试只读确认双端是否已经安全返城',0)
                    if confirm_safe_return(capture,run.vision.scene,stopped,stop.wait):
                        save_trace('failed_safe_return')
                        log(-1,'双端已安全返城，标记失败并继续其他副本：'+str(exc),0)
                        return 'failed_safe_return'
                    if stopped():
                        save_trace('stopped')
                        return 'stopped'
                save_trace('failed')
                log(-1,'停止：'+str(exc),0)
                try:
                    evidence_path=path.with_name(f'{path.stem}-{index}-failure.json')
                    age=None if captured_at is None else round(max(0,time.monotonic()-captured_at),3)
                    save_failure(evidence_path,failure_record(run,exc,index,name,age))
                    log(-1,'故障状态（本地）：'+str(evidence_path),0)
                except Exception as evidence_error:
                    log(-1,'故障状态保存失败：'+str(evidence_error),0)
                # Save only the last already-captured game frames locally; never
                # issue new game input or upload screenshots during recovery.
                if not isinstance(exc, InterruptedError) and last_images is not None:
                    for role, im in enumerate(last_images):
                        try:
                            evidence = path.with_name(f'{path.stem}-{index}-role{role}.png')
                            evidence.write_bytes(cv2.imencode('.png', im)[1].tobytes())
                            log(-1, '故障现场（本地）：'+str(evidence),0)
                        except Exception as save_error:
                            log(-1, '故障截图保存失败：'+str(save_error),0)
                raise
            save_trace(result)
            if run.reward_evidence is not None:
                for i,evidence in enumerate(run.reward_evidence):
                    log(i,'水果剧团礼盒回执：'+evidence.status,0)
            log(-1,result,0)
            return result
        checkpoint=QueueCheckpoint(path.with_suffix('.checkpoint.json'))
        def report(event):
            out.write(json.dumps(dict(time=time.strftime('%H:%M:%S'), role=-1,
                                      event='queue_status', **event),ensure_ascii=False)+'\n')
            try:
                checkpoint.record(event)
            except OSError as exc:
                log(-1,'检查点写入失败，JSONL日志仍保留：'+str(exc),0)
            if on_status is not None:
                on_status(dict(event))
            if event['state'] in ('complete','finished_with_skips','stopped','failed','incomplete'):
                emit(f"队列统计：已完成 {event['completed']}/{event['total']}，"
                     f"跳过 {event['skipped']}，未处理或未确认 {event['pending']} · {event['state']}")
        dungeon=''
        try:
            return run_queue(dungeons,rounds,run_one,stopped,report=report)
        finally:
            try:
                report_path=path.with_suffix('.summary.json')
                write_report(report_path,checkpoint)
                log(-1,'本轮汇总（本地）：'+str(report_path),0)
            except Exception as exc:
                log(-1,'本轮汇总保存失败：'+str(exc),0)


def validated_order(dungeons, rounds):
    if isinstance(dungeons, (str, bytes)) or type(rounds) is not int or not 1<=rounds<=99:
        raise ValueError('请选择副本并填写 1 至 99 的整数轮数')
    names = tuple(dungeons)
    if not names or any(not isinstance(n,str) or n not in DUNGEONS for n in names):
        raise ValueError('队列含未知副本或未选择副本')
    if len(set(names)) != len(names):
        raise ValueError('队列含重复副本，请使用轮数设置')
    return names*rounds


def run_queue(dungeons,rounds,run_one,stopped,*,report=None):
    order=validated_order(dungeons,rounds)
    completed = skipped = 0
    blocked = set()
    def record(state,index=0,name='',reason=''):
        if report is not None:
            event=dict(state=state,index=index,dungeon=name,completed=completed,skipped=skipped,
                       total=len(order),remaining=len(order)-completed,pending=len(order)-completed-skipped,reason=reason)
            if state=='started':
                event['plan']=list(order)
            report(event)
    record('started')
    for index,name in enumerate(order,1):
        if stopped():
            record('stopped',index,name,'未开始该项')
            return 'stopped'
        record('item_started',index,name)
        if name in blocked:
            skipped+=1
            record('item_blocked',index,name,'此前入场未确认成功，本队列不重复消耗该副本次数')
            continue
        try:
            result=run_one(name,index,len(order))
        except Exception as exc:
            if isinstance(exc, InterruptedError) and stopped():
                record('stopped',index,name,'当前项未确认完成')
                return 'stopped'
            record('failed',index,name,str(exc))
            raise ValueError(f'队列 {index}/{len(order)} · {name} 已停止：{exc}') from exc
        if result=='failed_safe_return':
            blocked.add(name)
            skipped+=1
            record('item_failed_returned',index,name,'未观察到双端结算，双方已安全返回；本队列不再重入此副本')
            continue
        if result=='skipped_unavailable':
            skipped+=1
            record('item_skipped',index,name,'创建按钮不可用且未发出入场操作')
            continue
        if result!='both_returned_after_settlement':
            record('stopped' if result=='stopped' else 'incomplete',index,name,str(result))
            return 'stopped'
        completed += 1
        record('item_complete',index,name)
    record('finished_with_skips' if skipped else 'complete')
    return 'queue_finished_with_skips' if skipped else 'queue_complete'


def swipe(user,window,rect,check,stopped,start,end,y,*,viewport=None):
    user.WindowFromPoint.argtypes=[wintypes.POINT]
    user.WindowFromPoint.restype=wintypes.HWND
    def move(x):
        check()
        if stopped():raise InterruptedError('队列已停止')
        dx,dy=viewport.physical((x,y)) if viewport else (round(x*rect.width/800),round(y*rect.height/448))
        point=wintypes.POINT(rect.x+dx,rect.y+dy)
        if user.WindowFromPoint(point)!=window.hwnd or not user.SetCursorPos(point.x,point.y):
            raise ValueError('目标位置被遮挡或窗口已变化')
    move(start)
    check()
    if stopped():raise InterruptedError('队列已停止')
    user.mouse_event(0x0002,0,0,0,0)
    try:
        for step in range(1,27):
            move(start+(end-start)*step/26)
            time.sleep(.014)
    finally:
        user.mouse_event(0x0004,0,0,0,0)


def gui():
    from duo_ui import launch
    launch(play,WindowsClientProvider)


if __name__=='__main__':
    import sys
    if sys.argv[1:]==['--self-test']:
        from duo_vision import DUNGEONS
        for name in DUNGEONS:
            r=Run(name)
            assert len(r.vision.route)==2 and all(r.vision.route) and not r.started
            assert r.vision.trail or r.vision.atlas.size
        assert len(DUNGEONS)==10
    elif sys.argv[1:]==['--ui-self-test']:
        from duo_ui import launch
        launch(play,WindowsClientProvider,smoke=True)
    else:
        gui()
