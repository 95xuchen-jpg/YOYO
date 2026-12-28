"""Read-only recovery after a known flow timeout; never performs any input."""
import time

SAFE_MAPS=frozenset(('port','beach','north_south'))

def confirm_safe_return(capture,scene,stopped,wait,*,clock=time.monotonic,timeout=8):
    deadline=clock()+timeout
    stable_since=None
    samples=0
    while not stopped() and clock()<deadline:
        try:
            images=capture()
            scenes=[scene(im) for im in images]
        except Exception:
            return False
        now=clock()
        if stopped() or now>=deadline:
            return False
        if len(scenes)==2 and all(s in SAFE_MAPS for s in scenes):
            if stable_since is None:
                stable_since=now
            samples+=1
            if samples>=3 and now-stable_since>=1:
                return True
        else:
            stable_since=None
            samples=0
        wait(.25)
    return False
