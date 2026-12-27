import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from duo_run import Run
from duo_windows import run_queue
from duo_checkpoint import QueueCheckpoint, safe_preentry_skip


class CheckpointTests(unittest.TestCase):
    def test_skip_requires_no_entry_attempts_and_safe_peer(self):
        run=Run('水果剧团')
        self.assertTrue(safe_preentry_skip(run,['other_detail','list']))
        self.assertFalse(safe_preentry_skip(run,['other_detail','room']))
        self.assertFalse(safe_preentry_skip(run,['other_detail','unknown']))
        run.create_attempts=1
        self.assertFalse(safe_preentry_skip(run,['other_detail','list']))

    def test_skip_does_not_count_as_completion(self):
        events=[]
        runner=Mock(side_effect=['skipped_unavailable','both_returned_after_settlement'])
        self.assertEqual(run_queue(['水果剧团','挑战十二生肖'],1,runner,lambda:False,report=events.append),'queue_finished_with_skips')
        self.assertEqual(events[-1]['completed'],1)
        self.assertEqual(events[-1]['skipped'],1)
        self.assertEqual(events[-1]['pending'],0)

    def test_checkpoint_keeps_confirmed_and_unconfirmed_distinct(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'status.json'
            cp=QueueCheckpoint(path)
            runner=Mock(side_effect=['both_returned_after_settlement','stopped'])
            run_queue(['水果剧团','挑战十二生肖'],1,runner,lambda:False,report=cp.record)
            data=json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual([i['status'] for i in data['items']],['settled_returned','unconfirmed'])
            self.assertEqual(data['resume_policy'],'manual_review_server_counts')
            self.assertFalse(path.with_suffix('.tmp').exists())

    def test_checkpoint_preserves_unstarted_items(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'status.json'
            runner=Mock()
            run_queue(['水果剧团'],2,runner,lambda:True,report=QueueCheckpoint(path).record)
            data=json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual([i['status'] for i in data['items']],['pending','pending'])
            runner.assert_not_called()
