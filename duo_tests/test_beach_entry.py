import unittest
from unittest.mock import Mock

import numpy as np

from duo_run import Run


class BeachEntryTests(unittest.TestCase):
    def setUp(self):
        self.run = Run('水果剧团')
        self.v = self.run.vision
        self.frame = np.zeros((448,800,3), np.uint8)

    def put(self, name, im):
        (x,y,u,v), pattern = self.v.patterns[name]
        im[y:v,x:u] = pattern

    def test_begin_on_beach_then_retry_create_if_detail_remains(self):
        for name in ('beach_title','port_daily'):
            self.put(name,self.frame)
        self.assertEqual(self.v.scene(self.frame),'beach')
        pair=[self.frame,self.frame]
        self.assertEqual(self.run.propose(0,pair,['beach','port'],0).name,'打开日常')
        for name in ('detail','fruit_detailname','create'):
            self.put(name,self.frame)
        self.assertEqual(self.v.scene(self.frame),'detail')
        action=self.run.propose(0,pair,['detail','list'],1)
        self.run.sent(0,action,None,1)
        self.assertEqual(self.run.propose(0,pair,['detail','list'],4),action)

    def test_both_characters_at_recorded_spawn_can_resume(self):
        for name in ('fruit_mapname','instance_exit','two_of_eight','team_invite_text'):
            self.put(name,self.frame)
        self.assertEqual(self.v.scene(self.frame),'field')
        self.v.coords.read=Mock(return_value=(4255,7488))
        pair=[self.frame,self.frame]
        self.run.observe(pair,['field','field'],1)
        self.assertFalse(self.run.started)
        self.run.observe(pair,['field','field'],2)
        for i in (0,1):
            self.assertEqual(self.run.propose(i,pair,['field','field'],2).name,'展开副本地图')

    def test_wrong_coordinates_do_not_resume(self):
        self.put('two_of_eight',self.frame)
        self.v.coords.read=Mock(side_effect=[(4255,7488),(5100,7488)]*2)
        for t in (1,2):
            self.run.observe([self.frame,self.frame],['field','field'],t)
        self.assertFalse(self.run.started)

    def test_seaside_label_alone_does_not_open_daily(self):
        self.put('beach_title',self.frame)
        self.assertEqual(self.v.scene(self.frame),'unknown')
