"""Bounded immutable image assets, shared only within the running process."""
from functools import lru_cache
import base64
import json
from pathlib import Path
import cv2
import numpy as np


@lru_cache(maxsize=16)
def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


@lru_cache(maxsize=256)
def decode_template(encoded,flags):
    data=cv2.imdecode(np.frombuffer(base64.b64decode(encoded),np.uint8),flags)
    if data is None:
        raise ValueError('无法解码游戏图像模板')
    data.setflags(write=False)
    return data
