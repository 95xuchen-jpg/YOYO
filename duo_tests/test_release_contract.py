import unittest
from pathlib import Path
from duo_ui_config import VERSION,AUTHOR

class ReleaseContractTests(unittest.TestCase):
    root=Path(__file__).resolve().parents[1]
    def test_version_is_consistent_with_package(self):
        self.assertEqual(VERSION,'2.2.0-rc3')
        self.assertIn(VERSION,(self.root/'duo_version_info.txt').read_text(encoding='utf8'))
        self.assertIn(VERSION,(self.root/'build_duo.ps1').read_text(encoding='utf8'))
    def test_author_in_executable_resources(self):
        self.assertEqual(AUTHOR,'杜蕾斯')
        self.assertIn(AUTHOR,(self.root/'duo_version_info.txt').read_text(encoding='utf8'))
    def test_manifest_never_claims_live_acceptance(self):
        build=(self.root/'build_duo.ps1').read_text(encoding='utf8')
        self.assertIn('live_game_verified = $false',build)
        self.assertIn('YOYO_DuoDungeon_V2.2.0_RC3_Win64.exe',build)
        self.assertIn('testCount -lt 208',build)
