"""Use fake Win32 windows. Never change the user's actual input mode."""
import os
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtCore import QSettings
from PyQt5.QtWidgets import QApplication, QMenu
from pynput import keyboard

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ime_mode as ime
import main


class SwitchTest(unittest.TestCase):
    def setUp(self):
        self.user = Mock()
        self.imm = Mock()
        self.user.GetForegroundWindow.return_value = 42
        self.user.GetKeyboardLayout.return_value = 0x08040804
        self.user.GetWindowThreadProcessId.return_value = 1
        self.imm.ImmIsIME.return_value = True
        self.imm.ImmGetDefaultIMEWnd.return_value = 50
        self.write = Mock()
        self.guard = Mock()
        for p in (patch.multiple(ime, _user32=self.user, _imm32=self.imm,
                                 _write=self.write, _watch_and_reapply=self.guard,
                                 SETTLE_SECONDS=0),
                  patch.object(ime, "_class_of", return_value="Edit")):
            p.start()
            self.addCleanup(p.stop)

    def test_english_layout_cannot_claim_a_chinese_switch(self):
        # An English layout can expose a compatibility IME window.
        self.user.GetKeyboardLayout.return_value = 0x04090409
        self.assertIsNone(ime.toggle())
        self.assertEqual(ime.last_info["reason"], "unsupported-layout")
        self.write.assert_not_called()
        self.imm.ImmGetDefaultIMEWnd.assert_not_called()

    def test_verified_result_without_scanning_children(self):
        for opened, target in ((0, "zh"), (1, "en")):
            with self.subTest(target=target), patch.object(ime, "_children") as children, \
                    patch.object(ime, "_send", side_effect=[
                        (True, opened), (True, 0x401), (True, 1-opened), (True, 0x401)]):
                self.assertEqual(ime.toggle(), target)
                self.write.assert_called_with(50, 0x401, target == "zh")
                children.assert_not_called()
                self.guard.assert_called()

    def test_reverted_switch_fails(self):
        with patch.object(ime, "_send", return_value=(True, 0)):
            self.assertIsNone(ime.toggle())
        self.assertEqual(self.write.call_count, 2)
        self.guard.assert_not_called()

    def test_focus_change_during_switch(self):
        self.user.GetForegroundWindow.side_effect = [42, 42, 43]
        with patch.object(ime, "_send", side_effect=[
                (True, 0), (True, 0), (True, 1), (True, 1)]):
            self.assertIsNone(ime.toggle())
        self.assertEqual(ime.last_info["reason"], "input-changed")
        self.guard.assert_not_called()


class OverlayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cfg = QSettings(os.path.join(tmp.name, "test.ini"), QSettings.IniFormat)
        with patch.object(main, "QSettings", return_value=cfg), \
                patch.object(keyboard, "Listener") as listener, \
                patch.multiple(main.InputPet, build_tray=Mock(), _ime_log=Mock(),
                               _start_mouse_listener=Mock(), _apply_auto_start=Mock()):
            self.pet = main.InputPet()
            self.callbacks = listener.call_args.kwargs
        self.addCleanup(self.pet.close)
        self.pet._ime_log = Mock()
        self.pet.show()

    def test_settings_and_drag_handle(self):
        pet = self.pet
        menu = QMenu()
        pet._populate_settings_menu(menu)
        actions = [a.text() for a in menu.actions()]
        self.assertFalse(any("调整位置" in a or "测试" in a for a in actions))
        self.assertTrue(any("Ctrl+F1" in a for a in actions))
        self.assertEqual(pet.windowTitle(), main.WINDOW_TITLE)
        screen = QApplication.primaryScreen().availableGeometry()
        pet.set_adjust_mode(True)
        for x in (-30000, 30000):
            pet.move(x, x)
            pet._clamp_to_screen()
            self.assertTrue(screen.contains(pet._ring_region().boundingRect()
                                            .translated(pet.pos())))

    def test_native_icon_sizes(self):
        icon = self.pet.windowIcon()
        sizes = {size.width() for size in icon.availableSizes()}
        self.assertTrue({16, 20, 24, 32, 48, 64, 128, 256} <= sizes)
        self.assertFalse(icon.pixmap(16, 16).isNull())

    def test_hotkey_modifier_releases_do_not_cover_status(self):
        with patch.object(self.pet, "_ime_switch") as switch, \
                patch.object(self.pet, "_mods_now", return_value="ctrl"):
            for k in [keyboard.Key.ctrl_l, keyboard.Key.f1]:
                self.callbacks["on_press"](k)
            for k in [keyboard.Key.f1, keyboard.Key.ctrl_l]:
                self.callbacks["on_release"](k)
            switch.assert_called_once()
            self.assertEqual(self.pet.cards, [])
        with patch.object(ime, "toggle", return_value=None), \
                patch.object(ime, "last_info", {"reason": "unsupported-layout"}):
            self.pet._ime_switch_worker(True)
            self.assertEqual(self.pet.cards[-1]["text"], "请先选择中文输入法")


if __name__ == "__main__":
    unittest.main()
