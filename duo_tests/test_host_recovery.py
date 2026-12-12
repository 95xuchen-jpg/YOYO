import unittest
import numpy as np
from duo_run import Run
from duo_vision import Action, DUNGEONS


class HostRecovery(unittest.TestCase):
    def setUp(self):
        self.run = Run('水果剧团')
        self.frame = np.zeros((448,800,3),np.uint8)
        self.frames = [self.frame,self.frame]

    def place(self,key):
        (x,y,u,v),pattern = self.run.vision.patterns[key]
        self.frame[y:v,x:u] = pattern

    def test_catalog_uses_filmed_cards_and_does_not_select_missing_titles(self):
        expected = {'fruit':(248,158),'clip7':(396,158),'zodiac':(248,300),
                    'ghost':(396,300),'dark':(543,300)}
        for key in expected:
            self.place(key+'_caption')
        for name,key in DUNGEONS.items():
            with self.subTest(name=name):
                action = Run(name).catalog_action(self.frame,10)
                if key in expected:
                    self.assertEqual(action.name,'选择队列副本')
                    x,y = expected[key]
                    self.assertLessEqual(abs(action.point[0]-x)+abs(action.point[1]-y),4)
                else:
                    self.assertEqual(action.name,'向后翻副本目录')

    def test_recover_after_confirmation_returns_to_detail(self):
        for key in ('detail','fruit_detailname','create'):
            self.place(key)
        scenes = ['detail','list']
        self.run.sent(0,Action('创建房间'),None,1)
        self.run.sent(0,Action('确认创建公开房'),None,3)
        self.run.observe(self.frames,scenes,4)
        self.assertIsNone(self.run.propose(0,self.frames,scenes,4))
        self.run.observe(self.frames,scenes,7)
        self.assertEqual(self.run.propose(0,self.frames,scenes,7).name,'创建房间')
        self.assertFalse(self.run.public_confirmed)

    def test_real_room_never_recreates(self):
        self.run.sent(0,Action('创建房间'),None,1)
        self.run.sent(0,Action('确认创建公开房'),None,3)
        scenes = ['room','list']
        for t in (4,8,12):
            self.run.observe(self.frames,scenes,t)
            self.assertIsNone(self.run.propose(0,self.frames,scenes,t))
        self.assertTrue(self.run.public_confirmed)

    def test_wrong_dungeon_does_not_create(self):
        for key in ('detail','clip7_detailname','create','detail_close'):
            self.place(key)
        self.assertEqual(self.run.vision.scene(self.frame),'other_detail')
        self.assertEqual(self.run.propose(0,self.frames,['other_detail','list'],5).name,'返回副本目录')
