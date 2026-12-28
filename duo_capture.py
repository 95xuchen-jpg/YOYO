"""Validate paired capture geometry before any recognition or input."""
import numpy as np


class CaptureUnavailable(ValueError):
    pass


MAX_CAPTURE_PIXELS=32_000_000


def capture_box(rects):
    if len(rects)!=2 or any(r.width<=0 or r.height<=0 for r in rects):
        raise CaptureUnavailable('双窗客户区尺寸无效')
    left=min(r.x for r in rects)
    top=min(r.y for r in rects)
    width=max(r.x+r.width for r in rects)-left
    height=max(r.y+r.height for r in rects)-top
    if width*height>MAX_CAPTURE_PIXELS:
        raise CaptureUnavailable('双窗距离过远或截图区域过大，请将窗口移近')
    return dict(left=left,top=top,width=width,height=height)


def crop_pair(frame,box,rects):
    frame=np.asarray(frame)
    expected=(box['height'],box['width'])
    if frame.ndim!=3 or frame.shape[:2]!=expected or frame.shape[2] not in (3,4) or frame.dtype!=np.uint8:
        raise CaptureUnavailable('截屏尺寸或像素格式异常')
    result=[]
    for rect in rects:
        x,y=rect.x-box['left'],rect.y-box['top']
        if not (0<=x<x+rect.width<=expected[1] and 0<=y<y+rect.height<=expected[0]):
            raise CaptureUnavailable('客户区超出本次截图范围')
        crop=frame[y:y+rect.height,x:x+rect.width,:3]
        if not np.any(crop):
            raise CaptureUnavailable('游戏截图为全黑，等待有效画面')
        result.append(crop)
    if len(result)!=2:
        raise CaptureUnavailable('未获取完整双窗截图')
    return result


def capture_fresh(timestamp,now,max_age=2.0):
    return timestamp is not None and 0<=now-timestamp<=max_age
