"""Closed input vocabulary and a Windows session-wide exclusive mouse lease."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
from math import isfinite

CLICK_ACTIONS=frozenset((
    '接受主号邀请','关闭邀请列表','邀请已绑定的副号','收起地图',
    '打开组队邀请','打开队伍页签','与目标交互','收起左侧面板',
    '地图未定位，重新展开','展开副本地图','途经地图路点','查看过关条件',
    '按当前坐标寻路','前往目标','选择队列副本','创建房间','改为公开房间',
    '确认创建公开房','打开日常','打开副本目录','打开副本资讯',
    '返回副本目录','打开房间列表','加入主号公开房','刷新房间列表',
    '双号到齐，开始挑战','前往领奖','继续副本对话'))
SWIPE_ACTIONS=frozenset(('解除游戏省电模式','向后翻副本目录','向前翻副本目录'))

def validate_game_action(action):
    if action.name not in CLICK_ACTIONS | SWIPE_ACTIONS:
        raise ValueError('禁止未登记的游戏输入：'+str(action.name))
    point=action.point
    if not isinstance(point,(tuple,list)) or len(point)!=2 or not all(isinstance(v,(int,float)) and isfinite(v) for v in point):
        raise ValueError('游戏操作坐标无效')
    x,y=point
    if not (0<x<800 and 0<y<448):
        raise ValueError('游戏操作坐标越界')
    return action.name

@contextmanager
def input_lease(kernel=None):
    kernel=kernel or ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR]
    kernel.CreateMutexW.restype=wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    kernel.WaitForSingleObject.restype=wintypes.DWORD
    kernel.ReleaseMutex.argtypes=[wintypes.HANDLE]
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.CreateMutexW(None,False,'Local\\YOYO_DuoDungeon_ExclusiveInput')
    if not handle:
        raise ValueError('无法建立双号输入互斥锁')
    owned=False
    try:
        result=kernel.WaitForSingleObject(handle,0)
        if result not in (0,0x80):
            raise ValueError('已有副本助手正在操作，或无法取得输入互斥锁')
        owned=True
        yield
    finally:
        try:
            if owned: kernel.ReleaseMutex(handle)
        finally:
            kernel.CloseHandle(handle)
