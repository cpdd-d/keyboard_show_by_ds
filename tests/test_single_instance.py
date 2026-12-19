# -*- coding: utf-8 -*-
"""单实例逻辑的回归测试（Win32 命名互斥体 + 窗口消息）。"""

import ctypes
import itertools
import os
import subprocess
import sys
import unittest

from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import main  # noqa: E402

_counter = itertools.count()


def _mutex_name(tag):
    return f"Local\\InputShowTest_{os.getpid()}_{next(_counter)}_{tag}"


def _release():
    if main._instance_mutex:
        main._k32.CloseHandle(main._instance_mutex)
    main._instance_mutex = None


class SingleInstanceTest(unittest.TestCase):
    def tearDown(self):
        _release()

    def test_second_process_is_rejected(self):
        mutex = _mutex_name("second")
        self.assertTrue(main._acquire_instance(mutex))

        code = (
            "import sys; sys.path.insert(0, %r); import main; "
            "print(main._acquire_instance(%r))"
        ) % (ROOT, mutex)
        out = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), "False")

    def test_can_acquire_again_after_release(self):
        mutex = _mutex_name("again")
        self.assertTrue(main._acquire_instance(mutex))
        _release()
        self.assertTrue(main._acquire_instance(mutex))

    def test_notify_missing_window_returns_false(self):
        self.assertFalse(main._notify_existing_instance("NoSuchWindow_InputShow"))


class NativeShowMessageTest(unittest.TestCase):
    """验证窗口消息能从 FindWindow 一直走到 InputPet.nativeEvent。"""

    TITLE = "InputShowTest_NativeShow"

    @classmethod
    def setUpClass(cls):
        from PyQt5.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _make_pet(self):
        """构造一个真实 InputPet，但屏蔽托盘/监听器/开机自启等副作用。"""
        patches = {
            "build_tray": lambda self: None,
            "_start_kb_listener": lambda self: None,
            "_start_mouse_listener": lambda self: None,
            "_apply_auto_start": lambda self: None,
        }
        saved = {name: getattr(main.InputPet, name) for name in patches}
        try:
            for name, fn in patches.items():
                setattr(main.InputPet, name, fn)
            pet = main.InputPet()
        finally:
            for name, fn in saved.items():
                setattr(main.InputPet, name, fn)

        pet.setWindowTitle(self.TITLE)
        pet.calls = 0
        pet._on_external_show = lambda: setattr(pet, "calls", pet.calls + 1)
        pet.show()
        self.app.processEvents()
        return pet

    @staticmethod
    def _close_pet(pet):
        pet.anim_timer.stop()
        pet._topmost_timer.stop()
        pet.close()

    def test_post_message_triggers_external_show(self):
        pet = self._make_pet()
        try:
            self.assertTrue(main._notify_existing_instance(self.TITLE))
            for _ in range(50):
                self.app.processEvents()
                if pet.calls:
                    break
            self.assertEqual(pet.calls, 1)
        finally:
            self._close_pet(pet)

    def test_native_event_ignores_other_messages(self):
        pet = self._make_pet()
        try:
            msg = wintypes.MSG()
            msg.message = main.SHOW_MESSAGE + 1
            ptr = ctypes.cast(ctypes.pointer(msg), ctypes.c_void_p)
            handled, _ = pet.nativeEvent(b"windows_generic_MSG", ptr)
            self.assertFalse(handled)
            self.assertEqual(pet.calls, 0)
        finally:
            self._close_pet(pet)


if __name__ == "__main__":
    unittest.main(verbosity=2)
