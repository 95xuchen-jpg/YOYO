"""Per-client physical-pixel transforms for dungeon automation."""
from dataclasses import dataclass
from math import isfinite
import cv2
import numpy as np

REF_W, REF_H = 800, 448
RATIO = 16/9
TOL = .055


class ViewportUnconfirmed(ValueError):
    pass


@dataclass(frozen=True)
class Viewport:
    x: int
    y: int
    width: int
    height: int

    def physical(self, point):
        x,y = point
        if not all(isfinite(v) for v in (x,y)) or not (0<=x<REF_W and 0<=y<REF_H):
            raise ValueError('游戏操作坐标超出有效画面')
        return (self.x+min(self.width-1,round(x*self.width/REF_W)),
                self.y+min(self.height-1,round(y*self.height/REF_H)))

    def client_normalized(self, point, rect):
        x,y = self.physical(point)
        if not (0<=x<rect.width and 0<=y<rect.height):
            raise ValueError('有效画面超出客户区')
        return (x*REF_W/rect.width,y*REF_H/rect.height)


def supported_shape(width,height):
    return width>=533 and height>=300 and any(abs(width/height-r)<TOL for r in (RATIO,1.6,4/3))


def dark_bar(strip):
    return strip.size>0 and float(np.mean(np.max(strip,axis=2)<=10))>=.997


def resolve_viewport(image):
    if image.ndim!=3 or image.shape[2]!=3:
        raise ValueError('无法确认游戏有效画面')
    h,w=image.shape[:2]
    if not supported_shape(w,h):
        raise ValueError('客户区尺寸或宽高比不受支持')
    if abs(w/h-RATIO)<TOL:
        return Viewport(0,0,w,h)
    vh=round(w/RATIO)
    top=(h-vh)//2
    bottom=top+vh
    if top<8 or not dark_bar(image[:top]) or not dark_bar(image[bottom:]):
        raise ViewportUnconfirmed('非16:9客户区未确认对称黑边，拒绝自动点击')
    band=max(4,min(12,vh//20))
    if dark_bar(image[top:top+band]) or dark_bar(image[bottom-band:bottom]) or float(np.std(image[top:bottom]))<12:
        raise ViewportUnconfirmed('非16:9客户区有效画面边界不明确')
    return Viewport(0,top,w,vh)


def normalize(image,viewport):
    x,y,w,h=viewport.x,viewport.y,viewport.width,viewport.height
    crop=image[y:y+h,x:x+w]
    if crop.shape[:2]!=(h,w):
        raise ValueError('截屏大小与有效画面不一致')
    interp=cv2.INTER_AREA if w>=REF_W and h>=REF_H else cv2.INTER_LINEAR
    return cv2.resize(crop,(REF_W,REF_H),interpolation=interp)
