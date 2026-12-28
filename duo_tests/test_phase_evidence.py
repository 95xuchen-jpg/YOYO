import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
import numpy as np
from duo_run import Run
from duo_phase_evidence import PhaseEvidence

class PhaseEvidenceTests(unittest.TestCase):
    def test_capture_records_control_visibility_not_enabled_state(self):
        with tempfile.TemporaryDirectory() as folder:
            trace=PhaseEvidence(folder,1,'水果剧团')
            run=Run('水果剧团')
            run.started=True
            run.vision.find=Mock(return_value=(400,350))
            frames=[np.full((448,800,3),50,np.uint8) for _ in range(2)]
            trace.observe(frames,['battle','battle'],run,5)
            frames[0][:]=0
            trace.observe(frames,['battle','battle'],run,7)
            trace.save('stopped')
            data=json.loads((Path(folder)/'index.json').read_text(encoding='utf8'))
            self.assertEqual(len(data['samples']),2)
            self.assertTrue(data['samples'][0]['auto_label_visible'])
            self.assertFalse(data['auto_battle_state_verified'])
            self.assertFalse(data['server_state_verified'])
            self.assertTrue((Path(folder)/data['samples'][0]['file']).exists())
    def test_unknown_scene_ignored(self):
        run=Run('水果剧团')
        trace=PhaseEvidence('.',1,'水果剧团')
        trace.observe([None,None],['unknown','unknown'],run,0)
        self.assertFalse(trace.samples)
    def test_max_24_samples(self):
        run=Run('水果剧团')
        frame=np.zeros((10,10,3),np.uint8)
        trace=PhaseEvidence('.',1,'水果剧团')
        for phase in range(4):
            run.started=phase>0
            for role in run.roles:
                role.settled=phase>=2
                role.returned=phase>=3
            for scene in ('detail','room','list','field','map','port','settle','beach','north_south'):
                trace.observe([frame,frame],[scene,scene],run,phase)
        self.assertEqual(len(trace.samples),24)
