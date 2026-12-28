import unittest
from unittest.mock import Mock
from duo_run import Role,drive
from duo_windows import run_queue

class SafeContinuationTests(unittest.TestCase):
    def test_failed_dungeon_not_reentered_later_in_queue(self):
        calls=[]
        events=[]
        def runner(name,index,total):
            calls.append(name)
            return 'failed_safe_return' if name=='水果剧团' else 'both_returned_after_settlement'
        self.assertEqual(run_queue(['水果剧团','挑战十二生肖'],2,runner,lambda:False,report=events.append),'queue_finished_with_skips')
        self.assertEqual(calls,['水果剧团','挑战十二生肖','挑战十二生肖'])
        self.assertEqual(events[-1]['completed'],2)
        self.assertEqual(events[-1]['skipped'],2)
        self.assertIn('item_failed_returned',[e['state'] for e in events])
        self.assertIn('item_blocked',[e['state'] for e in events])
    def test_safe_failure_requires_both_stable_ordinary_maps(self):
        r=Mock()
        r.roles=[Role(entered=True,aborted=True),Role(entered=True,settled=True,returned=True)]
        r.vision.key='fruit'
        r.vision.route=[[],[]]
        r.vision.trail=None
        r.vision.scene.side_effect=lambda im:im
        r.propose.return_value=None
        time=[0.]
        frames=iter([['port','port'],['unknown','port'],['port','port'],['port','port']])
        def capture():
            time[0]+=.4
            return next(frames)
        send=Mock()
        self.assertEqual(drive(r,capture,send,lambda:False,lambda _:None,Mock(),clock=lambda:time[0]),'failed_safe_return')
        send.assert_not_called()
    def test_one_aborted_and_peer_still_fighting_is_not_complete(self):
        r=Mock()
        r.roles=[Role(entered=True,aborted=True),Role(entered=True)]
        r.vision.key='fruit'
        r.vision.route=[[],[]]
        r.vision.trail=None
        r.vision.scene.side_effect=lambda im:im
        r.propose.return_value=None
        time=[0.]
        def capture():
            time[0]+=1
            return ['port','battle']
        with self.assertRaisesRegex(ValueError,'超过时限'):
            drive(r,capture,Mock(),lambda:False,lambda _:None,Mock(),duration=4,clock=lambda:time[0])
