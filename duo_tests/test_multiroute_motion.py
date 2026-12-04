import unittest
from unittest.mock import Mock, patch

import numpy as np

from duo_run import Run, unpack
from duo_trail import NAMES
from duo_vision import Action, atlas_point, atlas_world


class MultiRouteMotion(unittest.TestCase):
    def setUp(self):
        self.frames = [np.zeros((448,800,3),np.uint8)]*2

    def test_three_atlases_follow_both_roles_until_coordinates_arrive(self):
        for name in ('挑战十二生肖','十八铜人阵','史莱姆居地'):
            for i in (0,1):
                with self.subTest(name=name, role=i):
                    run=Run(name)
                    run.started=True
                    v,r=run.vision,run.roles[i]
                    target=run.world_target(i)
                    v.coords.read=Mock(return_value=(target[0]-1000,target[1]))
                    v.destination=Mock(return_value=Action('前往目标',(685,193)))
                    scenes=['unknown','unknown']
                    scenes[i]='map'
                    run.observe(self.frames,scenes,1)
                    run.sent(i,run.propose(i,self.frames,scenes,1),None,1)
                    self.assertFalse(r.routed)
                    for t,delta in ((4,850),(8,650)):
                        v.coords.read.return_value=(target[0]-delta,target[1])
                        run.observe(self.frames,scenes,t)
                        self.assertIsNone(run.propose(i,self.frames,scenes,t))
                    v.coords.read.return_value=target
                    run.observe(self.frames,scenes,10)
                    result=run.propose(i,self.frames,scenes,10)
                    self.assertEqual(result.name,'切换巡逻路点' if v.key=='clip7' else '收起地图')
                    self.assertFalse(run.roles[1-i].entered)

    def test_six_recorded_trails_wait_for_each_leg_and_retry_at_rest(self):
        for name in NAMES:
            for i in (0,1):
                with self.subTest(name=name,role=i):
                    run=Run(name)
                    run.started=True
                    v,r=run.vision,run.roles[i]
                    # Isolate motion from the separate party gate tested below.
                    v.trail.party_at=None
                    x,y=run.world_target(i)
                    scenes=['unknown','unknown']
                    scenes[i]='map'
                    v.coords.read=Mock(return_value=(x+1400,y+800))
                    with patch('duo_trail.arrow',return_value=(675,230)):
                        run.observe(self.frames,scenes,0)
                        action,leg=unpack(run.propose(i,self.frames,scenes,0))
                        self.assertEqual(action.name,'按当前坐标寻路')
                        run.sent(i,action,leg,0)
                        v.coords.read.return_value=(x+1100,y+650)
                        run.observe(self.frames,scenes,4)
                        self.assertIsNone(run.propose(i,self.frames,scenes,7))
                        retry=run.propose(i,self.frames,scenes,10)
                        self.assertEqual(retry.name,'坐标未推进，重新寻路')
                        run.sent(i,retry,None,10)
                        _,new_leg=unpack(run.propose(i,self.frames,scenes,11))
                        self.assertNotEqual(leg,new_leg)
                        v.coords.read.return_value=(x,y)
                        run.observe(self.frames,scenes,12)
                        done,idx=unpack(run.propose(i,self.frames,scenes,12))
                        run.sent(i,done,idx,12)
                        self.assertEqual(r.index,1)
                        self.assertIsNone(r.walk_goal)

    def test_fire_host_patrols_until_kill_counter_opens_gate(self):
        run=Run('勇闯火焰山')
        run.started=True
        for i,r in enumerate(run.roles):
            r.entered=True
            r.index=run.vision.trail.party_at[i]
        action,start=run.propose(0,self.frames,['field','field'],5)
        self.assertEqual(action.name,'重复清怪巡逻')
        self.assertEqual(start,run.vision.trail.patrol[0][0])
        run.kills_done=True
        self.assertTrue(run.party_ready())

    def test_slime_boss_clears_both_pending_patrol_destinations(self):
        run=Run('史莱姆居地')
        run.started=True
        run.vision.find=lambda im,name,**kw: (5,5) if name=='slime_ready' else None
        for r in run.roles:
            r.walk_goal=(400,280)
            r.walk_failures=2
        run.observe(self.frames,['battle','field'],8)
        for r in run.roles:
            self.assertEqual(r.index,2)
            self.assertIsNone(r.walk_goal)
            self.assertEqual(r.walk_failures,0)

    def test_party_only_retries_after_timeout_and_identity_check(self):
        run=Run('亚历山大帝')
        run.vision.find=lambda im,name,*region,**kw: (466,144) if name=='party_send' and not region else None
        with patch('duo_run.same_portrait',return_value=True) as portrait:
            panel=['party_panel','field']
            invite=run.party_action(0,self.frames,panel,0)
            run.sent(0,invite,None,0)
            self.assertIsNone(run.party_action(0,self.frames,panel,8))
            self.assertEqual(run.party_action(0,self.frames,panel,10).name,invite.name)
            portrait.return_value=False
            self.assertIsNone(run.party_action(0,self.frames,panel,12))

    def test_atlas_coordinate_round_trip_for_every_recorded_point(self):
        for name in ('挑战十二生肖','十八铜人阵','史莱姆居地'):
            v=Run(name).vision
            for route in v.route:
                for point in route:
                    self.assertEqual(atlas_point(v.key,atlas_world(v.key,point)),tuple(point))
