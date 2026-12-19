# -*- coding: utf-8 -*-
"""体积裁剪的回归测试。

分两层：
  1. 纯函数层：确认 build_trim 只删清单内的组件，必需组件一个不少。
  2. 产物层：如果 dist 下已有构建结果，直接断言产物体积与关键文件是否齐全。
     没有构建产物时自动跳过，不影响源码测试。
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import build_trim  # noqa: E402

PORTABLE_DIR = os.path.join(ROOT, "dist", "inputshow_portable")
ONEFILE_EXE = os.path.join(ROOT, "dist", "inputshow.exe")


class TrimFilterTest(unittest.TestCase):
    def test_drops_unused_and_keeps_required(self):
        binaries = [
            ("PyQt5\\Qt5\\bin\\Qt5Core.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\Qt5Gui.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\Qt5Widgets.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\Qt5Network.dll", "", "BINARY"),
            ("PyQt5\\QtNetwork.pyd", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\opengl32sw.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\libEGL.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\libGLESv2.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\d3dcompiler_47.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\Qt5Qml.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\Qt5QmlModels.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\Qt5Quick.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\Qt5WebSockets.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\Qt5Svg.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\Qt5DBus.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\libssl-1_1-x64.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\bin\\libcrypto-1_1-x64.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\platforms\\qwindows.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\platforms\\qminimal.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\platforms\\qoffscreen.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\platforms\\qwebgl.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\imageformats\\qico.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\imageformats\\qjpeg.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\imageformats\\qsvg.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\styles\\qwindowsvistastyle.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\bearer\\qgenericbearer.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\generic\\qtuiotouchplugin.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\iconengines\\qsvgicon.dll", "", "BINARY"),
            ("PyQt5\\Qt5\\plugins\\platformthemes\\qxdgdesktopportal.dll", "", "BINARY"),
        ]
        datas = [
            ("PyQt5\\Qt5\\translations\\qt_zh_CN.qm", "", "DATA"),
            ("PyQt5\\Qt5\\translations\\qtbase_zh_CN.qm", "", "DATA"),
        ]
        kept_bin, kept_data = build_trim.trim_analysis(binaries, datas)
        kept = {b[0] for b in kept_bin}
        self.assertEqual(
            kept,
            {
                "PyQt5\\Qt5\\bin\\Qt5Core.dll",
                "PyQt5\\Qt5\\bin\\Qt5Gui.dll",
                "PyQt5\\Qt5\\bin\\Qt5Widgets.dll",
                "PyQt5\\Qt5\\plugins\\platforms\\qwindows.dll",
                "PyQt5\\Qt5\\plugins\\imageformats\\qico.dll",
                "PyQt5\\Qt5\\plugins\\styles\\qwindowsvistastyle.dll",
            },
        )
        self.assertEqual(kept_data, [])

    def test_slash_and_backslash_are_equivalent(self):
        binaries = [("PyQt5/Qt5/bin/opengl32sw.dll", "", "BINARY")]
        self.assertEqual(build_trim.trim_analysis(binaries, [])[0], [])

    def test_unknown_entries_are_kept(self):
        binaries = [("vcruntime140.dll", "", "BINARY")]
        self.assertEqual(build_trim.trim_analysis(binaries, [])[0], binaries)


@unittest.skipUnless(os.path.isdir(PORTABLE_DIR), "没有 onedir 构建产物")
class PortableArtifactTest(unittest.TestCase):
    def _path(self, *parts):
        return os.path.join(PORTABLE_DIR, "_internal", *parts)

    def test_required_files_exist(self):
        for rel in (
            ("PyQt5", "Qt5", "bin", "Qt5Core.dll"),
            ("PyQt5", "Qt5", "bin", "Qt5Gui.dll"),
            ("PyQt5", "Qt5", "bin", "Qt5Widgets.dll"),
            ("PyQt5", "Qt5", "plugins", "platforms", "qwindows.dll"),
            ("PyQt5", "Qt5", "plugins", "styles", "qwindowsvistastyle.dll"),
            ("PyQt5", "Qt5", "plugins", "imageformats", "qico.dll"),
        ):
            self.assertTrue(os.path.isfile(self._path(*rel)), rel)

    def test_unused_files_are_gone(self):
        for rel in (
            ("PyQt5", "Qt5", "bin", "opengl32sw.dll"),
            ("PyQt5", "Qt5", "bin", "libEGL.dll"),
            ("PyQt5", "Qt5", "bin", "libGLESv2.dll"),
            ("PyQt5", "Qt5", "bin", "d3dcompiler_47.dll"),
            ("PyQt5", "Qt5", "bin", "Qt5Qml.dll"),
            ("PyQt5", "Qt5", "bin", "Qt5Quick.dll"),
            ("PyQt5", "Qt5", "bin", "Qt5QmlModels.dll"),
            ("PyQt5", "Qt5", "bin", "Qt5WebSockets.dll"),
            ("PyQt5", "Qt5", "bin", "Qt5Svg.dll"),
            ("PyQt5", "Qt5", "bin", "Qt5DBus.dll"),
            ("PyQt5", "Qt5", "bin", "Qt5Network.dll"),
            ("PyQt5", "QtNetwork.pyd"),
            ("PyQt5", "Qt5", "bin", "libssl-1_1-x64.dll"),
            ("PyQt5", "Qt5", "bin", "libcrypto-1_1-x64.dll"),
            ("PyQt5", "Qt5", "plugins", "platforms", "qwebgl.dll"),
            ("PyQt5", "Qt5", "plugins", "platforms", "qminimal.dll"),
            ("PyQt5", "Qt5", "plugins", "platforms", "qoffscreen.dll"),
            ("PyQt5", "Qt5", "plugins", "imageformats", "qjpeg.dll"),
        ):
            self.assertFalse(os.path.exists(self._path(*rel)), rel)
        self.assertFalse(
            os.path.isdir(self._path("PyQt5", "Qt5", "translations")),
            "Qt 翻译目录应已删除",
        )

    def test_portable_total_size_under_60mb(self):
        total = 0
        for dirpath, _, filenames in os.walk(PORTABLE_DIR):
            for name in filenames:
                total += os.path.getsize(os.path.join(dirpath, name))
        self.assertLess(total, 60 * 1024 * 1024, f"{total / 1048576:.2f} MB")


@unittest.skipUnless(os.path.isfile(ONEFILE_EXE), "没有 onefile 构建产物")
class OnefileArtifactTest(unittest.TestCase):
    def test_onefile_size_under_25mb(self):
        size = os.path.getsize(ONEFILE_EXE)
        self.assertLess(size, 25 * 1024 * 1024, f"{size / 1048576:.2f} MB")


if __name__ == "__main__":
    unittest.main(verbosity=2)
