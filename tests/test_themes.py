"""主题的可读性、菜单预览和旧版自定义配色兼容性。"""
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

from PyQt5.QtCore import QSettings
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QApplication, QMenu

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main  # noqa: E402


def _luminance(color):
    def linear(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b, _ = color.getRgbF()
    return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)


class ThemeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _make_pet(self, settings):
        # 不访问真实用户的配置，也不启动全局钩子或托盘。
        with patch.object(main, "QSettings", return_value=settings), \
             patch.multiple(main.InputPet, build_tray=lambda _: None,
                            _start_kb_listener=lambda _: None,
                            _start_mouse_listener=lambda _: None,
                            _apply_auto_start=lambda _: None):
            pet = main.InputPet()
        self.addCleanup(pet.close)
        return pet

    def test_readable_presets(self):
        self.assertGreaterEqual(len(main.THEMES), 12)
        for name, colors in main.THEMES.items():
            with self.subTest(theme=name):
                self.assertEqual(colors.keys(), main.DEFAULT_THEME.keys())
                for kind in ("kb", "ms"):
                    text = QColor(colors[kind + "_text"])
                    bg = QColor(colors[kind + "_bg"])
                    self.assertTrue(text.isValid() and bg.isValid())
                    low, high = sorted((_luminance(text), _luminance(bg)))
                    self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5)

    def test_legacy_custom_colors_survive_preset_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "theme.ini")
            settings = QSettings(path, QSettings.IniFormat)
            saved = dict(main.DEFAULT_THEME, kb_bg="#dde8ff", ms_text="#273c00")
            settings.setValue("theme_name", "自定义")
            for key, color in saved.items():
                settings.setValue(key + "_color", color)
            pet = self._make_pet(settings)
            pet.apply_theme("极光")
            self.assertEqual(pet._current_theme(), main.THEMES["极光"])
            settings.sync()
            new_pet = self._make_pet(QSettings(path, QSettings.IniFormat))
            self.assertEqual(new_pet.theme_name, "极光")
            menu = QMenu()
            new_pet._populate_settings_menu(menu)
            themes = next(a.menu() for a in menu.actions() if a.text() == "主题色")
            choices = {a.text(): a for a in themes.actions() if a.isCheckable()}
            self.assertTrue(choices["极光"].isChecked())
            for name in main.THEMES:
                self.assertFalse(choices[name].icon().isNull())
            choices["我的配色"].trigger()
            self.assertEqual(new_pet._current_theme(), saved)

    def test_color_picker_preview_tracks_background(self):
        dlg = main.ColorPreviewDialog(
            None, QColor("#ffffff"), "kb_bg", "Microsoft YaHei", 10, 1,
            **main.DEFAULT_THEME)
        self.addCleanup(dlg.close)
        dlg.cd.setCurrentColor(QColor("#e8f0f2"))
        image = dlg.preview.pixmap().toImage()
        self.assertEqual(image.pixelColor(image.width() // 2, image.height() // 2 - 10),
                         QColor("#e8f0f2"))


if __name__ == "__main__":
    unittest.main()
