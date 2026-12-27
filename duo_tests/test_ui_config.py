import json
import tempfile
import unittest
from pathlib import Path
from duo_ui_config import AUTHOR, validate_config, load_config, save_config, move_task


class UIConfigTests(unittest.TestCase):
    def test_author(self):
        self.assertEqual(AUTHOR,'杜蕾斯')

    def test_invalid_config_defaults(self):
        c=validate_config({'dungeons':['未知'],'rounds':100,'title_filter':''})
        self.assertEqual(c,{'dungeons':['水果剧团'],'rounds':1,'title_filter':'飘流'})

    def test_config_roundtrip_does_not_persist_window_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'config.json'
            save_config(path,{'dungeons':['十八铜人阵','水果剧团'],'rounds':3,'title_filter':'飘流','hwnd':123})
            c=load_config(path)
            self.assertEqual(c['dungeons'],['十八铜人阵','水果剧团'])
            self.assertEqual(c['rounds'],3)
            self.assertNotIn('hwnd',json.loads(path.read_text(encoding='utf8')))

    def test_corrupt_config_safe_default(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'config.json'
            path.write_text('{invalid',encoding='utf8')
            self.assertEqual(load_config(path)['rounds'],1)

    def test_reorder_is_bounded(self):
        names=['水果剧团','挑战十二生肖']
        self.assertEqual(move_task(names,1,-1),([names[1],names[0]],0))
        self.assertEqual(move_task(names,0,-1),(names,0))
