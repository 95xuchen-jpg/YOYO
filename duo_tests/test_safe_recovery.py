import unittest
from duo_safe_recovery import confirm_safe_return

class SafeRecoveryTests(unittest.TestCase):
    def run_frames(self,frames,timeout=8,stop_after=None):
        now=[0.]
        count=[0]
        def capture():
            count[0]+=1
            now[0]+=.25
            return frames[min(count[0]-1,len(frames)-1)]
        def wait(s):now[0]+=s
        result=confirm_safe_return(capture,lambda x:x,lambda:stop_after is not None and count[0]>=stop_after,wait,clock=lambda:now[0],timeout=timeout)
        return result,count[0]
    def test_three_stable_pairs_allow_continuation(self):
        self.assertEqual(self.run_frames([['port','beach']]),(True,3))
    def test_room_is_never_safe(self):
        self.assertFalse(self.run_frames([['room','port']])[0])
    def test_partial_return_is_never_safe(self):
        self.assertFalse(self.run_frames([['field','port']])[0])
    def test_transient_safe_frame_does_not_authorize_skip(self):
        self.assertFalse(self.run_frames([['port','port'],['unknown','port']])[0])
    def test_stop_blocks_continuation(self):
        self.assertFalse(self.run_frames([['port','port']],stop_after=2)[0])
    def test_capture_exception_does_not_authorize_skip(self):
        def capture():raise ValueError('identity changed')
        self.assertFalse(confirm_safe_return(capture,lambda x:x,lambda:False,lambda _:None))
