import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as R
from duo_capture import capture_box,CaptureUnavailable,MAX_CAPTURE_PIXELS
from duo_checkpoint import QueueCheckpoint
from duo_windows import run_queue
from duo_vision import DUNGEONS

class ResourceStressTests(unittest.TestCase):
    def test_two_4k_clients_fit_capture_budget(self):
        box=capture_box([R(x=-3840,y=0,width=3840,height=2160),R(x=0,y=0,width=3840,height=2160)])
        self.assertEqual(box,dict(left=-3840,top=0,width=7680,height=2160))
        self.assertLess(box['width']*box['height'],MAX_CAPTURE_PIXELS)
    def test_large_gap_rejected_before_grab(self):
        with self.assertRaisesRegex(CaptureUnavailable,'过大'):
            capture_box([R(x=0,y=0,width=3840,height=2160),R(x=100000,y=0,width=3840,height=2160)])
    def test_bad_rect_rejected(self):
        with self.assertRaises(CaptureUnavailable):
            capture_box([R(x=0,y=0,width=0,height=720),R(x=10,y=0,width=1280,height=720)])
    def test_990_task_checkpoint_is_compact_and_correct(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'checkpoint.json'
            cp=QueueCheckpoint(p)
            total=990
            cp.record(dict(state='started',index=0,plan=list(DUNGEONS)*99,completed=0,skipped=0,pending=total))
            data=json.loads(p.read_text(encoding='utf8'))
            self.assertEqual(len(data['items']),total)
            self.assertLess(p.stat().st_size,len(json.dumps(data,ensure_ascii=False,indent=2).encode('utf8')))
            self.assertFalse(p.with_suffix('.tmp').exists())
