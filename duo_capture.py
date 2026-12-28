"""Validate paired capture geometry before any recognition or input."""
import numpy as np


class CaptureUnavailable(ValueError):
    pass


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
