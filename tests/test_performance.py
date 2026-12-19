"""动画调度、隐藏窗口、连续输入和托盘资源回归测试。"""
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

from PyQt5.QtCore import QEvent, QRectF, QSettings, Qt
from PyQt5.QtGui import QRegion
from PyQt5.QtWidgets import QAction, QApplication, QMenu

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main  # noqa: E402


class OverlayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        settings = QSettings(os.path.join(tmp.name, "test.ini"), QSettings.IniFormat)
        self.addCleanup(settings.sync)
        clock = patch.object(main, "time")
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.clock.monotonic.return_value = 100.0
        with patch.object(main, "QSettings", return_value=settings), \
                patch.multiple(main.InputPet, build_tray=lambda _: None,
                               _start_kb_listener=lambda _: None,
                               _start_mouse_listener=lambda _: None,
                               _apply_auto_start=lambda _: None):
            self.pet = main.InputPet()
        self.pet.setAttribute(Qt.WA_DontShowOnScreen, True)
        self.pet.show()
        self.addCleanup(self.pet.close)

    def tick(self, elapsed):
        self.clock.monotonic.return_value = 100.0 + elapsed
        self.pet._on_anim_tick()

    def test_static_card_and_idle_ring_use_one_shot_wakeups(self):
        p = self.pet
        p._add_card("Ctrl+S", "kb")
        self.assertTrue(p.anim_timer.isActive())
        for i in range(1, 40):
            if not p.anim_timer.isActive():
                break
            self.tick(i / 60)
        self.assertFalse(p.anim_timer.isActive())
        self.assertTrue(p._wake_timer.isSingleShot())
        self.assertTrue(p._wake_timer.isActive())
        self.assertEqual(p.cards[0]["x"], p.cards[0]["target_x"])
        with patch.object(p, "_refresh_mask") as mask:
            self.tick(p.kb_dur - main.FADE_OUT + 0.01)
            self.assertTrue(p.anim_timer.isActive())
            mask.assert_not_called()
        self.tick(p.kb_dur)
        self.assertFalse(p.cards)
        self.assertFalse(p.anim_timer.isActive())
        self.assertTrue(p._wake_timer.isActive())
        self.assertFalse(p.show_ring)
        self.assertEqual(p.mask(), p._ring_region())
        self.tick(main.IDLE_RING_DELAY)
        self.assertTrue(p.show_ring)
        self.assertFalse(p._wake_timer.isActive())

    def test_input_and_settings_interrupt_wait(self):
        p = self.pet
        p._add_card("A", "kb")
        self.tick(0.55)
        self.tick(0.60)
        self.assertTrue(p._wake_timer.isActive())
        p.set_font_size(14)
        self.assertTrue(p.anim_timer.isActive())
        self.tick(1.05)
        p.set_kb_dur(1.0)
        self.assertFalse(p.cards)
        p._add_card("左键", "mouse")
        self.assertFalse(p._wake_timer.isActive())
        self.assertTrue(p.anim_timer.isActive())
        p._on_toggle_mouse(False)
        self.assertFalse(p.anim_timer.isActive())
        self.assertEqual(p.mask(), p._ring_region())

    def test_hidden_overlay_pauses_rendering_but_keeps_hotkeys(self):
        from pynput import keyboard

        p = self.pet
        with patch.object(keyboard, "Listener") as listener:
            p._start_kb_listener()
        press = listener.call_args.kwargs["on_press"]
        p._add_card("B", "kb")
        p.hide()
        with patch.object(p, "_ime_hotkey_hit", return_value=False) as hotkey:
            press(keyboard.Key.enter)
            hotkey.assert_called_once_with(keyboard.Key.enter)
        p.card_signal.emit("C", "kb")
        self.assertFalse(p.cards)
        self.assertFalse(p._kb_pressed_times)
        self.assertFalse(p.anim_timer.isActive())
        self.assertFalse(p._wake_timer.isActive())
        self.assertFalse(p._topmost_timer.isActive())
        p.show()
        self.assertTrue(p._topmost_timer.isActive())
        self.assertTrue(p.show_ring)
        p._add_card("D", "kb")
        self.assertEqual([c["text"] for c in p.cards], ["D"])

    def test_mouse_hover_coalesces_before_gui_processes_signals(self):
        from pynput import mouse

        p = self.pet
        with patch.object(mouse, "Listener") as listener:
            p._start_mouse_listener()
        move = listener.call_args.kwargs["on_move"]
        p.hover_signal.disconnect(p._on_hover_change)
        transitions = []
        p.hover_signal.connect(transitions.append)
        for _ in range(50):
            move(*p._ring_center_global)
        move(p.x(), p.y())
        p.hide()
        move(*p._ring_center_global)
        self.assertEqual(transitions, [True, False])

    def test_masks_cover_cards_during_repeated_input(self):
        p = self.pet
        for idx, (_, scale) in enumerate(main.SCALE_OPTIONS):
            p.set_scale(scale)
            p.set_card_size(main.CARDSIZE_OPTIONS[idx][1])
            for frame in range(150):
                self.tick(idx * 3 + frame / 60)
                if frame < 55 and frame % 5 == 0:
                    p._add_card("Ctrl+S", "kb")
                    p._add_card("左键", "mouse")
                self.assertLessEqual(len(p.cards), 2 * main.MAX_VISIBLE)
                for c in p.cards:
                    rect = QRectF(c["x"] * scale, c["y"] * scale,
                                  c["w"] * scale, main.CARD_H * p.card_size * scale)
                    visible = rect.toAlignedRect().intersected(p.rect())
                    self.assertTrue((QRegion(visible) - p.mask()).isEmpty())

    def test_rebuilding_tray_does_not_retain_old_menus(self):
        p = self.pet
        menu = p._tray_menu = QMenu(p)
        p._rebuild_tray_menu()
        submenus = len(menu.findChildren(QMenu))
        actions = len(menu.findChildren(QAction))
        for _ in range(5):
            p._rebuild_tray_menu()
            self.app.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertEqual(len(menu.findChildren(QMenu)), submenus)
        self.assertEqual(len(menu.findChildren(QAction)), actions)


if __name__ == "__main__":
    unittest.main()
