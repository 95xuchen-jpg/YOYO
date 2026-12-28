import unittest
from types import SimpleNamespace as R
import numpy as np
from duo_capture import crop_pair,CaptureUnavailable,capture_fresh

class CaptureContractTests(unittest.TestCase):
    def setUp(self):
        self.box=dict(left=-80,top=-20,width=120,height=60)
        self.rects=[R(x=-80,y=-20,width=50,height=40),R(x=-20,y=-10,width=60,height=50)]
        self.frame=np.full((60,120,4),80,np.uint8)
    def test_negative_desktop_coordinates(self):
        a,b=crop_pair(self.frame,self.box,self.rects)
        self.assertEqual(a.shape,(40,50,3))
        self.assertEqual(b.shape,(50,60,3))
    def test_black_one_side_is_rejected(self):
        self.frame[:40,:50]=0
        with self.assertRaises(CaptureUnavailable):crop_pair(self.frame,self.box,self.rects)
    def test_truncated_frame_is_rejected(self):
        with self.assertRaises(CaptureUnavailable):crop_pair(self.frame[:-1],self.box,self.rects)
    def test_wrong_dtype_is_rejected(self):
        with self.assertRaises(CaptureUnavailable):crop_pair(self.frame.astype(float),self.box,self.rects)
    def test_outside_geometry_is_rejected(self):
        self.rects[0].x=-81
        with self.assertRaises(CaptureUnavailable):crop_pair(self.frame,self.box,self.rects)
    def test_missing_role_is_rejected(self):
        with self.assertRaises(CaptureUnavailable):crop_pair(self.frame,self.box,self.rects[:1])
    def test_capture_age_bound(self):
        self.assertTrue(capture_fresh(10,12))
        self.assertFalse(capture_fresh(10,12.01))
        self.assertFalse(capture_fresh(None,12))
        self.assertFalse(capture_fresh(12,10))
