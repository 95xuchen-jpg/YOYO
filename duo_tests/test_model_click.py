import unittest

import numpy as np

from duo_run import Run
from duo_windows import paired_bounds


class ModelClickTests(unittest.TestCase):
    def setUp(self):
        self.run = Run('水果剧团')
        self.vision = self.run.vision
        self.frame = np.full((448,800,3),40,np.uint8)

    def place(self, key, point=None):
        (x,y,_,_), needle = self.vision.patterns[key]
        if point is not None:
            x,y = point
        h,w = needle.shape[:2]
        self.frame[y:y+h,x:x+w] = needle

    def test_cursor_over_caption_needs_both_enabled_ends(self):
        self.place('detail')
        self.place('fruit_detailname')
        self.place('create_left_edge')
        self.assertIsNone(self.vision.create_button(self.frame))
        self.place('create_right_edge')
        self.assertEqual(self.vision.scene(self.frame),'detail')
        self.assertEqual(self.vision.create_button(self.frame),(603,400))

    def test_body_below_marker_is_reacquired_after_folding(self):
        self.place('quest',(85,180))
        self.place('fruit_guard_body',(82,222))
        self.place('panel_fold')
        self.assertEqual(self.run.model_action(self.frame,1).name,'收起左侧面板')
        self.place('panel_unfold')
        a = self.run.model_action(self.frame,1)
        self.assertEqual(a.name,'与目标交互')
        self.assertTrue(82 <= a.point[0] < 106 and 222 < a.point[1] < 264)
        self.run.sent(1,a,None,7)
        self.assertNotEqual(self.run.model_action(self.frame,1).point,a.point)

    def test_three_missed_clicks_allow_one_new_approach(self):
        role = self.run.roles[1]
        role.model_clicks = 3
        a = self.run.model_action(self.frame,1)
        self.assertEqual(a.name,'重新靠近目标')
        self.run.sent(1,a,None,8)
        self.assertFalse(role.routed)
        self.assertEqual(role.model_clicks,0)
        role.model_clicks = 3
        with self.assertRaisesRegex(ValueError,'遮挡'):
            self.run.model_action(self.frame,1)

    def test_overlap_layout_fits_work_area_and_preserves_client_ratio(self):
        bounds = paired_bounds((-1920,40,0,1080),[(960,540)]*2,[(16,48)]*2)
        (x,y,w,h),(xx,yy,ww,hh) = bounds
        self.assertTrue(-1920<=x and x+w<xx and xx+ww<=0)
        for x,y,w,h in bounds:
            self.assertTrue(40<=y and y+h<=1080)
            self.assertAlmostEqual((w-16)/(h-48),16/9,places=2)
