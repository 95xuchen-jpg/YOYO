import base64
import unittest
from unittest.mock import Mock
import cv2
import numpy as np
from duo_cache import decode_template
from duo_coords import Coordinates
from duo_run import Run, poll_interval


class PerformanceCacheTests(unittest.TestCase):
    def test_decode_cache_is_immutable_and_exact(self):
        im=np.arange(64,dtype=np.uint8).reshape(8,8)
        encoded=base64.b64encode(cv2.imencode('.png',im)[1]).decode()
        a=decode_template(encoded,cv2.IMREAD_GRAYSCALE)
        b=decode_template(encoded,cv2.IMREAD_GRAYSCALE)
        self.assertIs(a,b)
        np.testing.assert_array_equal(a,im)
        self.assertFalse(a.flags.writeable)

    def test_coordinate_cache_uses_exact_pixels(self):
        c=Coordinates()
        c.decode_crop=Mock(side_effect=[(10,20),(11,20),None])
        frame=np.zeros((448,800,3),np.uint8)
        self.assertEqual(c.read(frame,False),(10,20))
        self.assertEqual(c.read(frame.copy(),False),(10,20))
        frame[104,681]=255
        self.assertEqual(c.read(frame,False),(11,20))
        self.assertIsNone(c.read(frame,True))
        self.assertEqual(c.decode_crop.call_count,3)

    def test_coordinate_cache_is_bounded(self):
        c=Coordinates()
        c.decode_crop=Mock(return_value=None)
        frame=np.zeros((448,800,3),np.uint8)
        for i in range(20):
            frame[104,681]=i*10
            c.read(frame,False)
        self.assertLessEqual(len(c.recent),8)

    def test_mutable_route_state_is_isolated(self):
        a,b=Run('水果剧团'),Run('水果剧团')
        a.vision.route[0].clear()
        self.assertTrue(b.vision.route[0])
        a,b=Run('亚历山大帝'),Run('亚历山大帝')
        a.vision.trail.routes[0].clear()
        self.assertTrue(b.vision.trail.routes[0])

    def test_only_both_battle_slow_down(self):
        self.assertEqual(poll_interval(['battle','battle']),.25)
        for pair in (['battle','settle'],['room','room'],['map','battle']):
            self.assertEqual(poll_interval(pair),.12)
