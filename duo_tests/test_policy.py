import ast
import unittest
from pathlib import Path
from unittest.mock import Mock
from duo_vision import Action
from duo_policy import CLICK_ACTIONS,SWIPE_ACTIONS,validate_game_action,input_lease

class PolicyTests(unittest.TestCase):
    def test_all_current_action_literals_are_classified(self):
        internal={'重新靠近目标','坐标未推进，重新寻路','切换巡逻路点','重复清怪巡逻','已到路线坐标','重新定位目标'}
        for name in ('duo_run.py','duo_vision.py'):
            tree=ast.parse((Path(__file__).resolve().parents[1]/name).read_text(encoding='utf8'))
            actions={n.args[0].value for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='Action' and n.args and isinstance(n.args[0],ast.Constant)}
            self.assertFalse(actions-CLICK_ACTIONS-SWIPE_ACTIONS-internal)
    def test_known_action(self):
        self.assertEqual(validate_game_action(Action('创建房间',(601,399))),'创建房间')
    def test_sweep_and_unknown_actions_rejected(self):
        for name in ('扫荡','确认扫荡','一键完成','未知'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_game_action(Action(name,(100,100)))
    def test_invalid_coordinates(self):
        for p in ((0,0),(800,1),(-1,5),(2,448),(float('nan'),20),None):
            with self.subTest(p=p),self.assertRaises(ValueError):
                validate_game_action(Action('创建房间',p))
    def kernel(self,result):
        k=Mock();k.CreateMutexW.return_value=123;k.WaitForSingleObject.return_value=result;return k
    def test_lease_released_after_error(self):
        k=self.kernel(0)
        with self.assertRaises(RuntimeError):
            with input_lease(k):raise RuntimeError()
        k.ReleaseMutex.assert_called_once_with(123)
        k.CloseHandle.assert_called_once_with(123)
    def test_second_worker_denied(self):
        k=self.kernel(258)
        with self.assertRaises(ValueError):
            with input_lease(k):self.fail('second lease accepted')
        k.ReleaseMutex.assert_not_called()
        k.CloseHandle.assert_called_once_with(123)
    def test_abandoned_mutex_acquired_and_released(self):
        k=self.kernel(0x80)
        with input_lease(k):pass
        k.ReleaseMutex.assert_called_once_with(123)
