import unittest
from duo_ui_config import strict_config,progress_summary

class UISafetyTests(unittest.TestCase):
    def test_valid_configuration(self):
        self.assertEqual(strict_config(['水果剧团'],2,' 飘流 ')['title_filter'],'飘流')
    def test_empty_or_duplicate_not_silently_saved(self):
        for items in ([],['水果剧团','水果剧团'],['未知']):
            with self.subTest(items=items), self.assertRaises(ValueError):
                strict_config(items,1,'飘流')
    def test_invalid_rounds_rejected(self):
        for count in (0,100,True,'2'):
            with self.subTest(count=count), self.assertRaises(ValueError):
                strict_config(['水果剧团'],count,'飘流')
    def test_blank_title_rejected(self):
        with self.assertRaises(ValueError):
            strict_config(['水果剧团'],1,' ')
    def test_progress_keeps_skips_separate(self):
        text=progress_summary(dict(completed=2,skipped=3,total=10,pending=5))
        self.assertIn('已完成 2/10',text)
        self.assertIn('跳过 3',text)
        self.assertIn('未处理或未确认 5',text)
