import json
import tempfile
import unittest
from pathlib import Path
from duo_run import Run
from duo_diagnostics import failure_record,save_failure

class DiagnosticTests(unittest.TestCase):
    def test_lobby_failure_contains_attempts_and_no_verified_server_claim(self):
        r=Run('水果剧团');r.create_attempts=2;r.join_attempts=1
        d=failure_record(r,ValueError('房间超时'),3,'水果剧团')
        self.assertEqual(d['phase'],'lobby')
        self.assertEqual(d['lobby']['create_attempts'],2)
        self.assertEqual(d['queue_index'],3)
        self.assertFalse(d['server_state_verified'])
    def test_partial_entry_and_settlement_phase(self):
        r=Run('水果剧团');r.start_sent_at=1;r.partial_entry=True
        self.assertEqual(failure_record(r,ValueError(),1,'水果剧团')['phase'],'entry')
        r.started=True;r.roles[0].settled=True
        d=failure_record(r,ValueError(),1,'水果剧团',2.1)
        self.assertEqual(d['phase'],'settlement')
        self.assertTrue(d['roles'][0]['settled'])
        self.assertFalse(d['roles'][1]['settled'])
        self.assertEqual(d['last_capture_age_seconds'],2.1)
    def test_save_json_is_atomic_and_local(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'failure.json'
            save_failure(p,{'reason':'中文错误'})
            self.assertEqual(json.loads(p.read_text(encoding='utf8'))['reason'],'中文错误')
            self.assertFalse(p.with_suffix('.tmp').exists())
