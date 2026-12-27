"""Recorded UI templates at diverse physical sizes; not live game screenshots."""
import unittest
from unittest.mock import Mock
import cv2
import numpy as np

from duo_geometry import resolve_viewport, normalize
from duo_run import Run
from duo_vision import DUNGEONS
from duo_windows import run_queue


def frame_for(vision, title):
    frame=np.full((448,800,3),40,np.uint8)
    for key in ('detail','detail_close',title+'_detailname','create'):
        box,pattern=vision.patterns[key]
        x,y,u,v=box
        frame[y:v,x:u]=pattern
    return frame


def scaled(frame,size):
    image=cv2.resize(frame,size,interpolation=cv2.INTER_LINEAR)
    return normalize(image,resolve_viewport(image))


class RecognitionMatrix(unittest.TestCase):
    pass


def positive(name,size):
    def test(self):
        run=Run(name)
        v=run.vision
        im=scaled(frame_for(v,v.key),size)
        self.assertIsNotNone(v.find(im,v.key+'_detailname'))
        self.assertIsNotNone(v.create_button(im))
        self.assertEqual(v.scene(im),'detail')
        self.assertEqual(run.propose(0,[im,im],['detail','list'],10).name,'创建房间')
    return test


def negative(name):
    def test(self):
        run=Run(name)
        other=Run('挑战十二生肖' if name=='水果剧团' else '水果剧团')
        im=scaled(frame_for(other.vision,other.vision.key),(960,540))
        sc=run.vision.scene(im)
        self.assertNotEqual(sc,'detail')
        action=run.propose(0,[im,im],[sc,'list'],10)
        self.assertTrue(action is None or action.name!='创建房间')
    return test


for number,name in enumerate(DUNGEONS):
    for size in ((800,450),(1280,720),(1920,1080)):
        setattr(RecognitionMatrix,f'test_{number}_{size[0]}_selected_detail',positive(name,size))
    setattr(RecognitionMatrix,f'test_{number}_wrong_detail_no_create',negative(name))


class QueueStressTests(unittest.TestCase):
    def test_990_items_keep_exact_order(self):
        names=list(DUNGEONS)
        runner=Mock(return_value='both_returned_after_settlement')
        self.assertEqual(run_queue(names,99,runner,lambda:False),'queue_complete')
        self.assertEqual(runner.call_count,990)
        self.assertEqual([c.args[0] for c in runner.call_args_list],names*99)

    def test_failure_stops_without_marking_next_items(self):
        names=list(DUNGEONS)
        events=[]
        runner=Mock(side_effect=['both_returned_after_settlement']*499+[ValueError('故障')])
        with self.assertRaises(ValueError):
            run_queue(names,99,runner,lambda:False,report=events.append)
        self.assertEqual(runner.call_count,500)
        self.assertEqual(events[-1]['completed'],499)
        self.assertEqual(events[-1]['pending'],491)

    def test_many_skips_are_never_success(self):
        names=list(DUNGEONS)
        events=[]
        runner=Mock(return_value='skipped_unavailable')
        self.assertEqual(run_queue(names,99,runner,lambda:False,report=events.append),'queue_finished_with_skips')
        self.assertEqual(events[-1]['completed'],0)
        self.assertEqual(events[-1]['skipped'],990)

    def test_stop_during_long_queue(self):
        runner=Mock(return_value='both_returned_after_settlement')
        self.assertEqual(run_queue(list(DUNGEONS),99,runner,lambda:runner.call_count>=250),'stopped')
        self.assertEqual(runner.call_count,250)
