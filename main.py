#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""键盘 + 鼠标 输入显示"""
import ctypes
import math
import os
import sys
import threading
import time
from ctypes import wintypes

from PyQt5.QtWidgets import (
    QApplication, QWidget, QMenu, QAction, QActionGroup,
    QSystemTrayIcon, QColorDialog, QDialog, QVBoxLayout,
    QHBoxLayout, QLabel, QPushButton, QFileDialog, QMessageBox,
    QGridLayout, QCheckBox,
)
from PyQt5.QtCore import (
    Qt, QTimer, QRectF, QPointF, QPoint, QSettings,
    QCoreApplication, QLocale, pyqtSignal,
)
from PyQt5.QtGui import (
    QPainter, QColor, QPen, QFont, QFontDatabase, QFontMetrics,
    QIcon, QPixmap, QRegion,
)

try:
    import ime_mode
except Exception:
    ime_mode = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_MUTEX_NAME = "Local\\BlueFatFishPet_SingleInstance_v1"
INSTANCE_EVENT_NAME = "Local\\BlueFatFishPet_SingleInstance_Show_v1"

# ---------- 逻辑尺寸 ----------
BASE_W, BASE_H = 380, 110
CARD_H = 28
CARD_PAD = 22
CARD_GAP = 6
CARD_RADIUS = 9
CARD_PEN_W = 1.8
RING_R = 16
RING_HIT_PAD = 10

ROW_KB_Y = 34
ROW_MS_Y = 78

DEFAULT_FONT_SIZE = 10
IDLE_RING_DELAY = 5.0
DEFAULT_FPS = 60
MAX_VISIBLE = 3
FADE_IN = 0.12
FADE_OUT = 0.30
SLIDE_IN_DIST = 60
SLIDE_OUT_DIST = 45

LONG_PRESS_THRESHOLD = 0.6
TOPMOST_INTERVAL = 2000
KEY_STUCK_TIMEOUT = 5.0

# ---------- 单实例（Win32 命名互斥体 + 窗口消息，不依赖 QtNetwork） ----------
_ERROR_ALREADY_EXISTS = 183

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
_k32.CreateMutexW.restype = wintypes.HANDLE
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.CloseHandle.restype = wintypes.BOOL

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
_user32.RegisterWindowMessageW.restype = wintypes.UINT
_user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.FindWindowW.restype = wintypes.HWND
_user32.PostMessageW.argtypes = [
    wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.PostMessageW.restype = wintypes.BOOL

WINDOW_TITLE = "BlueFatFishPet"
SHOW_MESSAGE = _user32.RegisterWindowMessageW(
    "BlueFatFishPet_SingleInstance_Show_v1")

_instance_mutex = None


def _notify_existing_instance(window_title=WINDOW_TITLE):
    """找到已有实例的主窗口并投递“显示”消息。

    返回 False 表示没找到窗口。刚启动时窗口可能还没建好，短暂重试。
    """
    for _ in range(30):
        hwnd = _user32.FindWindowW(None, window_title)
        if hwnd:
            _user32.PostMessageW(hwnd, SHOW_MESSAGE, 0, 0)
            return True
        time.sleep(0.02)
    return False


def _acquire_instance(mutex_name=INSTANCE_MUTEX_NAME):
    """尝试成为唯一实例。成功返回 True。"""
    global _instance_mutex
    mutex = _k32.CreateMutexW(None, False, mutex_name)
    if not mutex:
        return True
    if ctypes.get_last_error() == _ERROR_ALREADY_EXISTS:
        _k32.CloseHandle(mutex)
        _notify_existing_instance()
        return False
    _instance_mutex = mutex
    return True


# ---------- 颜色 ----------
C_RING = QColor(0x3A, 0x5A, 0xB0)
C_RING_HOVER = QColor(0x60, 0x88, 0xE8)
C_KB_EDGE = QColor(0x1E, 0x30, 0x68)
C_MS_EDGE = QColor(0xE0, 0x80, 0x30)
C_ADJUST_BORDER = QColor(0xFF, 0x88, 0x00, 200)

DEFAULT_THEME = {
    "kb_text": "#243366",
    "kb_bg": "#FFFFFF",
    "ms_text": "#804010",
    "ms_bg": "#FFF3E0",
}

THEMES = {
    "默认蓝橙": dict(DEFAULT_THEME),
    "暗夜": {
        "kb_text": "#EAEAEA", "kb_bg": "#2A2D34",
        "ms_text": "#FFD08A", "ms_bg": "#3A3F48",
    },
    "清新绿": {
        "kb_text": "#1B5E20", "kb_bg": "#E8F5E9",
        "ms_text": "#00695C", "ms_bg": "#E0F2F1",
    },
    "樱花粉": {
        "kb_text": "#880E4F", "kb_bg": "#FCE4EC",
        "ms_text": "#6A1B9A", "ms_bg": "#F3E5F5",
    },
    "极简灰": {
        "kb_text": "#222222", "kb_bg": "#F5F5F5",
        "ms_text": "#222222", "ms_bg": "#E8E8E8",
    },
}
_CLASSIC_THEMES = frozenset(THEMES)
THEMES.update({
    "极光": {
        "kb_text": "#72F4CE", "kb_bg": "#092F36",
        "ms_text": "#B6CDFF", "ms_bg": "#162A51",
    },
    "霓虹": {
        "kb_text": "#73E8FF", "kb_bg": "#201144",
        "ms_text": "#FF9BD9", "ms_bg": "#410D3B",
    },
    "海盐": {
        "kb_text": "#0B3E82", "kb_bg": "#D6ECFF",
        "ms_text": "#00515D", "ms_bg": "#AFF5EF",
    },
    "日落": {
        "kb_text": "#541127", "kb_bg": "#FF9E8D",
        "ms_text": "#592B0D", "ms_bg": "#FFD274",
    },
    "墨竹": {
        "kb_text": "#E4F8B6", "kb_bg": "#173B32",
        "ms_text": "#19342E", "ms_bg": "#B7DE9C",
    },
    "琥珀": {
        "kb_text": "#FFCC65", "kb_bg": "#39230E",
        "ms_text": "#FFE9D4", "ms_bg": "#752E16",
    },
    "高对比": {
        "kb_text": "#FFFFFF", "kb_bg": "#000000",
        "ms_text": "#000000", "ms_bg": "#FFEE00",
    },
})


def _card_edge(text_color, is_keyboard, theme_name):
    """保留原有五套主题的蓝橙描边，其余主题的描边随文字变色。"""
    if theme_name in _CLASSIC_THEMES:
        return C_KB_EDGE if is_keyboard else C_MS_EDGE
    return text_color


def _theme_icon(theme):
    """菜单色样。上方为键盘，下方为鼠标，中间短线表示文字颜色。"""
    pm = QPixmap(32, 32)
    pm.setDevicePixelRatio(2)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    for kind, y in (("kb", 1), ("ms", 9)):
        ink = QColor(theme[kind + "_text"])
        painter.setPen(QPen(ink, 1))
        painter.setBrush(QColor(theme[kind + "_bg"]))
        painter.drawRoundedRect(QRectF(0.5, y, 15, 6), 2, 2)
        painter.drawLine(5, y + 3, 11, y + 3)
    painter.end()
    return QIcon(pm)

DUR_OPTIONS = [("1 秒", 1.0), ("1.5 秒", 1.5),
               ("2 秒", 2.0), ("3 秒", 3.0)]
SCALE_OPTIONS = [("小", 0.8), ("中", 1.0), ("大", 1.3)]
CARDSIZE_OPTIONS = [("紧凑", 0.85), ("标准", 1.0), ("宽松", 1.2)]
FPS_OPTIONS = [("30 fps", 30), ("60 fps", 60),
               ("90 fps", 90), ("120 fps", 120)]
FSIZE_OPTIONS = [("小 8", 8), ("中 10", 10),
                 ("大 12", 12), ("特大 14", 14)]


# ==========================================================
#  中/英切换热键设置
# ==========================================================
class HotkeyDialog(QDialog):
    """独立的热键设置窗口：录制 2~4 个键的组合，并即时显示当前组合。"""

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.setWindowTitle("中/英切换热键")
        self.setModal(False)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.setMinimumWidth(520)

        title = QLabel("当前的切换组合")
        title.setStyleSheet("color: #555;")

        tip = QLabel("录制一个不常用的组合键，例如 Ctrl+Shift+Alt+F12。按 Esc 取消。\n"
                     "使用微软拼音时，先在「按键」中取消默认的中/英文模式切换键。\n"
                     "关闭此窗口，在输入框里按热键。纯英文键盘无法切换中文。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color: #666;")

        self.combo_label = QLabel()
        self.combo_label.setAlignment(Qt.AlignCenter)
        self.combo_label.setMinimumHeight(52)
        self.combo_label.setStyleSheet(
            "font-size: 20px; font-weight: bold; padding: 8px;"
            "background: #EEF2F8; border: 1px solid #C9D6E8;"
            "border-radius: 6px;")

        self.enable_box = QCheckBox("启用中/英切换热键")
        self.enable_box.toggled.connect(self._on_enable)

        self.status_label = QLabel("")
        self.status_label.setMinimumHeight(20)
        self.status_label.setStyleSheet("color: #777;")

        btn_record = QPushButton("录制新组合键")
        btn_default = QPushButton("恢复默认")
        btn_close = QPushButton("关闭")
        for b in (btn_record, btn_default, btn_close):
            b.setMinimumHeight(30)
        btn_record.clicked.connect(self._start_capture)
        btn_default.clicked.connect(self._reset_default)
        btn_close.clicked.connect(self.close)

        row_top = QHBoxLayout()
        row_top.addWidget(btn_record)
        row_top.addWidget(btn_default)
        row_top.addStretch(1)

        row_bottom = QHBoxLayout()
        row_bottom.addStretch(1)
        row_bottom.addWidget(btn_close)

        vbox = QVBoxLayout(self)
        vbox.setSpacing(8)
        vbox.addWidget(title)
        vbox.addWidget(self.combo_label)
        vbox.addWidget(tip)
        vbox.addWidget(self.enable_box)
        vbox.addLayout(row_top)
        vbox.addLayout(row_bottom)
        vbox.addWidget(self.status_label)

        self.pet.ime_capture_state.connect(self._on_capture_state)
        self.sync_from_pet()
        self.resize(520, self.sizeHint().height())

    def sync_from_pet(self):
        self.combo_label.setText(self.pet._ime_hotkey_text())
        self.enable_box.blockSignals(True)
        self.enable_box.setChecked(self.pet.ime_hotkey_enabled)
        self.enable_box.blockSignals(False)
        if not self.pet._ime_capture:
            self.status_label.setText("")

    def _on_enable(self, on):
        self.pet._on_toggle_ime_hotkey(on)

    def _start_capture(self):
        self.pet._ime_start_capture()
        self.status_label.setText("请按下新的组合键…（Esc 取消）")

    def _reset_default(self):
        self.pet.set_ime_hotkey(0x70, "ctrl", show_card=True)
        self.combo_label.setText(self.pet._ime_hotkey_text())
        self.status_label.setText("已恢复默认")

    def _on_capture_state(self, state):
        if state == "started":
            self.status_label.setText("请按下新的组合键…（Esc 取消）")
        elif state == "ok":
            self.combo_label.setText(self.pet._ime_hotkey_text())
            self.status_label.setText("已保存")
        elif state == "cancelled":
            self.status_label.setText("已取消")
        elif state == "timeout":
            self.status_label.setText("未捕获到组合键，请重试")

    def done(self, result):
        self.pet.cancel_ime_capture()
        super().done(result)


# ==========================================================
#  颜色预览 + 主题自定义
# ==========================================================
class ColorPreviewDialog(QDialog):
    def __init__(self, parent, initial_color, preview_type,
                    font_family, font_size, card_size,
                    kb_text, ms_text, kb_bg, ms_bg):
        super().__init__(parent)
        self.setWindowTitle("自定义颜色")
        self.color = QColor(initial_color)
        self.preview_type = preview_type
        self.font_family = font_family
        self.font_size = font_size
        self.card_size = card_size
        self.kb_text = kb_text
        self.ms_text = ms_text
        self.kb_bg = kb_bg
        self.ms_bg = ms_bg

        self.preview = QLabel()
        self.preview.setFixedSize(280, 90)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet(
            "background-color: #2b2b2b; border-radius: 6px;")

        self.cd = QColorDialog(self.color)
        self.cd.setWindowFlags(Qt.Widget)
        self.cd.setOption(QColorDialog.DontUseNativeDialog, True)
        self.cd.setOption(QColorDialog.NoButtons, True)
        # 部分中文区域设置会把 RGB 数值显示成「〈〉」等标点。
        self.cd.setLocale(QLocale.c())
        self.cd.setFont(QFont("Microsoft YaHei", 9))
        self.cd.currentColorChanged.connect(self._on_color_changed)

        btn_ok = QPushButton("确定")
        btn_cancel = QPushButton("取消")
        btn_ok.clicked.connect(self.accept)
        btn_cancel.clicked.connect(self.reject)

        vbox = QVBoxLayout(self)
        vbox.addWidget(self.preview, alignment=Qt.AlignCenter)
        vbox.addWidget(self.cd)
        hbox = QHBoxLayout()
        hbox.addStretch(1)
        hbox.addWidget(btn_ok)
        hbox.addWidget(btn_cancel)
        vbox.addLayout(hbox)

        self._refresh_preview()

    def _on_color_changed(self, c):
        self.color = c
        self._refresh_preview()

    def _refresh_preview(self):
        pm = _paint_card_preview(
            self.preview.size(), self.preview_type, self.color,
            self.font_family, self.font_size, self.card_size,
            self.kb_text, self.ms_text, self.kb_bg, self.ms_bg)
        self.preview.setPixmap(pm)


class ThemeDialog(QDialog):
    def __init__(self, parent, theme_dict,
                    font_family, font_size, card_size):
        super().__init__(parent)
        self.setWindowTitle("自定义主题")
        self.kb_text = QColor(theme_dict["kb_text"])
        self.ms_text = QColor(theme_dict["ms_text"])
        self.kb_bg = QColor(theme_dict["kb_bg"])
        self.ms_bg = QColor(theme_dict["ms_bg"])
        self.font_family = font_family
        self.font_size = font_size
        self.card_size = card_size

        self.kb_preview = QLabel()
        self.kb_preview.setFixedSize(200, 56)
        self.ms_preview = QLabel()
        self.ms_preview.setFixedSize(200, 56)

        grid = QGridLayout()
        grid.addWidget(QLabel("键盘"), 0, 0, 1, 2)
        grid.addWidget(self.kb_preview, 1, 0, 1, 2)
        btn_kb_text = QPushButton("文字颜色…")
        btn_kb_text.clicked.connect(lambda: self._pick("kb_text"))
        btn_kb_bg = QPushButton("背景颜色…")
        btn_kb_bg.clicked.connect(lambda: self._pick("kb_bg"))
        grid.addWidget(btn_kb_text, 2, 0)
        grid.addWidget(btn_kb_bg, 2, 1)

        grid.addWidget(QLabel("鼠标"), 3, 0, 1, 2)
        grid.addWidget(self.ms_preview, 4, 0, 1, 2)
        btn_ms_text = QPushButton("文字颜色…")
        btn_ms_text.clicked.connect(lambda: self._pick("ms_text"))
        btn_ms_bg = QPushButton("背景颜色…")
        btn_ms_bg.clicked.connect(lambda: self._pick("ms_bg"))
        grid.addWidget(btn_ms_text, 5, 0)
        grid.addWidget(btn_ms_bg, 5, 1)

        btn_ok = QPushButton("保存为我的配色")
        btn_cancel = QPushButton("取消")
        btn_ok.clicked.connect(self.accept)
        btn_cancel.clicked.connect(self.reject)
        hbox = QHBoxLayout()
        hbox.addStretch(1)
        hbox.addWidget(btn_ok)
        hbox.addWidget(btn_cancel)

        vbox = QVBoxLayout(self)
        vbox.addLayout(grid)
        vbox.addLayout(hbox)
        self._refresh()

    def _pick(self, key):
        dlg = ColorPreviewDialog(
            self, getattr(self, key), key, self.font_family,
            self.font_size, self.card_size, **self.result_theme())
        if dlg.exec_() == QDialog.Accepted:
            setattr(self, key, dlg.color)
            self._refresh()
        dlg.deleteLater()

    def _refresh(self):
        theme = self.result_theme()
        self.kb_preview.setPixmap(_paint_card_preview(
            self.kb_preview.size(), "kb_text", self.kb_text,
            self.font_family, self.font_size, self.card_size, **theme))
        self.ms_preview.setPixmap(_paint_card_preview(
            self.ms_preview.size(), "ms_text", self.ms_text,
            self.font_family, self.font_size, self.card_size, **theme))

    def result_theme(self):
        return {
            "kb_text": self.kb_text.name(),
            "ms_text": self.ms_text.name(),
            "kb_bg": self.kb_bg.name(),
            "ms_bg": self.ms_bg.name(),
        }


def _paint_card_preview(size, preview_type, focus_color,
                        font_family, font_size, card_size,
                        kb_text, ms_text, kb_bg, ms_bg):
    pm = QPixmap(size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)

    card_h = CARD_H * card_size
    card_pad = CARD_PAD * card_size
    radius = CARD_RADIUS * card_size
    pen_w = CARD_PEN_W * card_size

    f = QFont(font_family)
    f.setPixelSize(max(8, int(round(font_size * 1.33))))
    f.setBold(True)
    fm = QFontMetrics(f)

    is_kb = preview_type.startswith("kb")
    if is_kb:
        fill = QColor(kb_bg)
        tcol = QColor(kb_text)
        text = "Ctrl + S"
    else:
        fill = QColor(ms_bg)
        tcol = QColor(ms_text)
        text = "左键"

    if preview_type.endswith("_text"):
        tcol = focus_color
    else:
        fill = focus_color
    edge = _card_edge(tcol, is_kb, "自定义")

    w = fm.horizontalAdvance(text) + card_pad
    x = (pm.width() - w) / 2
    y = (pm.height() - card_h) / 2

    p.setPen(QPen(edge, pen_w))
    p.setBrush(fill)
    p.drawRoundedRect(QRectF(x, y, w, card_h), radius, radius)
    p.setFont(f)
    p.setPen(tcol)
    p.drawText(QRectF(x, y, w, card_h),
                         Qt.AlignHCenter | Qt.AlignVCenter, text)
    p.end()
    return pm


# ==========================================================
#  主窗口
# ==========================================================
class InputPet(QWidget):
    card_signal = pyqtSignal(str, str)
    hover_signal = pyqtSignal(bool)
    show_menu_signal = pyqtSignal(int, int)
    ime_captured_signal = pyqtSignal(int, str)
    ime_capture_state = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        QCoreApplication.setOrganizationName("BlueFatFish")
        QCoreApplication.setApplicationName("BlueFatFishPet")
        self.setWindowTitle(WINDOW_TITLE)
        self.settings = QSettings(
            QSettings.IniFormat, QSettings.UserScope,
            "BlueFatFish", "BlueFatFishPet")

        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        self.kb_enabled = self.settings.value("kb_enabled", True, type=bool)
        self.mouse_enabled = self.settings.value(
            "mouse_enabled", True, type=bool)
        self.kb_dur = float(self.settings.value("kb_dur", 1.5))
        self.scale = float(self.settings.value("scale", 1.0))
        self.auto_start = self.settings.value("auto_start", False, type=bool)
        self.adjust_mode = self.settings.value(
            "adjust_mode", False, type=bool)
        self.font_key = self.settings.value("font_key", "默认")
        self.font_size = int(self.settings.value(
            "font_size", DEFAULT_FONT_SIZE))
        self.fps = int(self.settings.value("fps", DEFAULT_FPS))
        self.card_size = float(self.settings.value("card_size", 1.0))

        self.theme_name = self.settings.value("theme_name", "默认蓝橙")
        self.kb_text_color = self.settings.value(
            "kb_text_color", DEFAULT_THEME["kb_text"])
        self.ms_text_color = self.settings.value(
            "ms_text_color", DEFAULT_THEME["ms_text"])
        self.kb_bg_color = self.settings.value(
            "kb_bg_color", DEFAULT_THEME["kb_bg"])
        self.ms_bg_color = self.settings.value(
            "ms_bg_color", DEFAULT_THEME["ms_bg"])
        # 旧版只保存当前配色。首次换主题时也保留原先的自定义颜色。
        self._custom_palette = self.settings.value("custom_palette")
        if self.theme_name == "自定义":
            self._custom_palette = self._current_theme()
        elif (not isinstance(self._custom_palette, dict)
              or self._custom_palette.keys() != DEFAULT_THEME.keys()):
            self._custom_palette = None

        self._custom_family = None
        custom_path = self.settings.value("custom_font_path", "")
        if custom_path and os.path.exists(custom_path):
            fam = self._load_custom_font(custom_path)
            if fam:
                self._custom_family = fam

        self.cards = []
        self.last_activity = 0.0
        self.show_ring = True
        self._ring_hover = False
        self._hover_requested = False
        self._overlay_visible = False
        self._dragging = False
        self._drag_pos = None
        self._last_tick = time.monotonic()
        self._kb_listener = None
        self._kb_mods = set()
        self._kb_pending_mods = set()
        self._kb_pressed_times = {}
        # 中/英切换热键（Ctrl+F1，由 pynput 的全局钩子捕获）
        self.ime_hotkey_enabled = self.settings.value(
            "ime_hotkey_enabled", True, type=bool)
        self.ime_hotkey_vk = int(self.settings.value("ime_hotkey_vk", 0x70))
        self.ime_hotkey_mods = str(self.settings.value("ime_hotkey_mods", "ctrl"))
        self._ime_capture = False
        self._ime_last_trigger = 0.0
        self._ime_holding = False
        self._ime_switching = False
        self._ime_capture_timer = QTimer(self)
        self._ime_capture_timer.setSingleShot(True)
        self._ime_capture_timer.timeout.connect(self._ime_capture_timeout)
        self._mouse_listener = None
        self._hotkey_dialog = None
        self._ring_menu = None
        self._menu_showing = False
        self._right_press_in_ring = False

        self._ring_center_global = (0, 0)
        self._ring_radius_global = (RING_R + RING_HIT_PAD)

        self.setFixedSize(int(BASE_W * self.scale),
                                 int(BASE_H * self.scale))
        avail = QApplication.primaryScreen().availableGeometry()
        # 主屏左侧或上方的副屏使用负坐标。
        if self.settings.contains("pos_x") and self.settings.contains("pos_y"):
            self.move(int(self.settings.value("pos_x")),
                      int(self.settings.value("pos_y")))
            self._clamp_to_screen()
        else:
            self.move(avail.center().x() - self.width() // 2,
                      avail.bottom() - self.height() - 40)

        self.setWindowIcon(self._make_tray_icon())
        self.build_tray()

        self.card_signal.connect(self._add_card)
        self.hover_signal.connect(self._on_hover_change)
        self.show_menu_signal.connect(self._show_ring_menu)
        self.ime_captured_signal.connect(self._on_ime_captured)

        self.anim_timer = QTimer(self)
        self.anim_timer.setInterval(max(8, int(1000 / self.fps)))
        self.anim_timer.timeout.connect(self._on_anim_tick)

        # 卡片静止和等待圆环恢复时，只在下次画面变化时唤醒。
        self._wake_timer = QTimer(self)
        self._wake_timer.setSingleShot(True)
        self._wake_timer.setTimerType(Qt.PreciseTimer)
        self._wake_timer.timeout.connect(self._on_anim_tick)

        self._topmost_timer = QTimer(self)
        self._topmost_timer.setInterval(TOPMOST_INTERVAL)
        self._topmost_timer.timeout.connect(self._enforce_topmost)

        self._update_ring_cache()
        self._apply_mouse_mode()

        self._start_kb_listener()
        self._start_mouse_listener()
        self._apply_auto_start()

    # =================================================== 圆环缓存 / 掩码
    def _update_ring_cache(self):
        wx, wy = self.x(), self.y()
        self._ring_center_global = (
            wx + self.width() // 2,
            wy + self.height() // 2)
        self._ring_radius_global = (RING_R + RING_HIT_PAD) * self.scale

    def _set_click_through(self, on):
        """非拖动模式下让 Qt 忽略窗口自身的鼠标事件。

        注意：这个属性在 Windows 上并不会设置 WS_EX_TRANSPARENT（实测
        exstyle 完全不变），所以它既不负责"穿透"也不负责"挡住桌面" ——
        真正的分区穿透由 _refresh_mask() 的窗口掩码完成。这里只保证
        非拖动模式下 Qt 不去处理落在圆环上的鼠标事件（右键菜单走全局钩子）。
        """
        self.setAttribute(Qt.WA_TransparentForMouseEvents, bool(on))

    def _apply_mouse_mode(self):
        # 穿透完全交给窗口掩码（见 _refresh_mask），不使用 WS_EX_TRANSPARENT：
        # 该样式位会让系统在命中测试时跳过整个窗口，圆环随之收不到右键，
        # 点击穿到桌面会弹出系统右键菜单并抢走焦点，导致程序菜单无法关闭。
        self._set_click_through(not self.adjust_mode)
        self._refresh_mask()
        self.update()

    def _ring_region(self):
        s = self.scale
        cx = int(BASE_W * s / 2)
        cy = int(BASE_H * s / 2)
        r = int((RING_R + RING_HIT_PAD) * s)
        return QRegion(cx - r, cy - r, 2 * r, 2 * r, QRegion.Ellipse)

    def _refresh_mask(self):
        """按模式设置窗口掩码。

        掩码是 Windows 上唯一能"分区域穿透"的机制：掩码以外的点击系统不会
        派发给本窗口，从而落到下层窗口；掩码以内的点击会被本窗口接收。
        （WS_EX_TRANSPARENT 与 WM_NCHITTEST→HTTRANSPARENT 实测都做不到分区域：
        前者让整个窗口被系统跳过、圆环也随之失效，后者对本窗口完全不起作用。）

        代价：setMask 会裁剪绘制，所以掩码必须覆盖所有需要显示的内容 ——
        非拖动模式下有卡片时要把卡片一起并进来，否则卡片会被裁掉。
        """
        s = self.scale
        region = self._ring_region()
        card_h = CARD_H * self.card_size
        for c in self.cards:
            # 每次位置变化都同步更新掩码，只需覆盖当前位置及淡出时
            # 绘制的左移/上移范围。向外取整，另留 4px 给描边和抗锯齿。
            dx = SLIDE_OUT_DIST if c["kind"] == "kb" else 0
            dy = SLIDE_OUT_DIST if c["kind"] == "mouse" else 0
            bounds = QRectF((c["x"] - dx) * s, (c["y"] - dy) * s,
                            (c["w"] + dx) * s, (card_h + dy) * s)
            rect = bounds.toAlignedRect().adjusted(-4, -4, 4, 4)
            region |= QRegion(rect.intersected(self.rect()))
        if region != self.mask():
            self.setMask(region)

    def set_adjust_mode(self, on):
        self.adjust_mode = bool(on)
        self.settings.setValue("adjust_mode", self.adjust_mode)
        self._apply_mouse_mode()

    def _on_hover_change(self, hovering):
        if self._overlay_visible and self._ring_hover != hovering:
            self._ring_hover = hovering
            self.update()

    def moveEvent(self, e):
        super().moveEvent(e)
        self._update_ring_cache()

    # =================================================== 位置保存
    def _save_position(self):
        self.settings.setValue("pos_x", self.x())
        self.settings.setValue("pos_y", self.y())

    def open_hotkey_dialog(self):
        if self._hotkey_dialog is None:
            self._hotkey_dialog = HotkeyDialog(self)
        self._hotkey_dialog.sync_from_pet()
        self._hotkey_dialog.show()
        self._hotkey_dialog.raise_()
        self._hotkey_dialog.activateWindow()

    # =================================================== 圆环菜单
    def _show_ring_menu(self, gx, gy):
        # 防重入：exec_() 会阻塞嵌套事件循环
        if getattr(self, "_menu_showing", False):
            return
        self._menu_showing = True
        try:
            menu = QMenu()
            menu.setWindowFlags(
                menu.windowFlags() | Qt.WindowStaysOnTopHint)

            # 一级：拖动模式
            act_adjust = QAction("拖动模式", menu, checkable=True)
            act_adjust.setChecked(self.adjust_mode)
            act_adjust.toggled.connect(self.set_adjust_mode)
            menu.addAction(act_adjust)

            # 一级：设置（二级菜单 = 原操作面板）
            settings_menu = menu.addMenu("设置")
            self._populate_settings_menu(settings_menu)

            menu.addSeparator()

            # 一级：退出
            act_quit = QAction("退出", menu)
            act_quit.triggered.connect(QApplication.quit)
            menu.addAction(act_quit)

            # 用 exec_()：阻塞等待用户选择，右键的 release 已经过去，
            # 不会再被菜单当作"立即确认"。
            menu.exec_(QPoint(int(gx), int(gy)))
        finally:
            self._menu_showing = False

    def _populate_settings_menu(self, parent):
            # 键盘按键显示
        act_kb = QAction("键盘按键显示", parent, checkable=True)
        act_kb.setChecked(self.kb_enabled)
        act_kb.toggled.connect(self._on_toggle_kb)
        parent.addAction(act_kb)

        # 鼠标点击显示
        act_ms = QAction("鼠标点击显示", parent, checkable=True)
        act_ms.setChecked(self.mouse_enabled)
        act_ms.toggled.connect(self._on_toggle_mouse)
        parent.addAction(act_ms)

        # 中/英切换热键：打开独立设置窗口（组合键可能较长，菜单里只做入口）
        label = "切换热键：" + self._ime_hotkey_text() + "…"
        if not self.ime_hotkey_enabled:
            label += "（已停用）"
        act_ime = QAction(label, parent)
        act_ime.triggered.connect(self.open_hotkey_dialog)
        parent.addAction(act_ime)

        # 显示时长
        dur_menu = parent.addMenu("显示时长")
        dur_group = QActionGroup(parent)
        for label, sec in DUR_OPTIONS:
            act = QAction(label, parent, checkable=True)
            act.setChecked(abs(sec - self.kb_dur) < 0.01)
            act.triggered.connect(
                lambda _=False, s=sec: self.set_kb_dur(s))
            dur_menu.addAction(act)
            dur_group.addAction(act)

        # 面板大小
        scale_menu = parent.addMenu("面板大小")
        scale_group = QActionGroup(parent)
        for label, val in SCALE_OPTIONS:
            act = QAction(label, parent, checkable=True)
            act.setChecked(abs(val - self.scale) < 0.01)
            act.triggered.connect(
                lambda _=False, v=val: self.set_scale(v))
            scale_menu.addAction(act)
            scale_group.addAction(act)

        # 卡片尺寸
        csize_menu = parent.addMenu("卡片尺寸")
        csize_group = QActionGroup(parent)
        for label, val in CARDSIZE_OPTIONS:
            act = QAction(label, parent, checkable=True)
            act.setChecked(abs(val - self.card_size) < 0.01)
            act.triggered.connect(
                lambda _=False, v=val: self.set_card_size(v))
            csize_menu.addAction(act)
            csize_group.addAction(act)

        # 刷新率
        fps_menu = parent.addMenu("刷新率")
        fps_group = QActionGroup(parent)
        for label, val in FPS_OPTIONS:
            act = QAction(label, parent, checkable=True)
            act.setChecked(val == self.fps)
            act.triggered.connect(
                lambda _=False, v=val: self.set_fps(v))
            fps_menu.addAction(act)
            fps_group.addAction(act)

        # 主题色
        theme_menu = parent.addMenu("主题色")
        theme_group = QActionGroup(theme_menu)
        palettes = dict(THEMES)
        if self._custom_palette:
            palettes["自定义"] = self._custom_palette
        for name, palette in palettes.items():
            label = "我的配色" if name == "自定义" else name
            act = QAction(_theme_icon(palette), label, theme_menu, checkable=True)
            act.setIconVisibleInMenu(True)
            act.setChecked(name == self.theme_name)
            # Windows 菜单的勾选标记会被图标占用，另以粗体突出当前项。
            if act.isChecked():
                font = act.font()
                font.setBold(True)
                act.setFont(font)
            act.triggered.connect(
                lambda _=False, n=name: self.apply_theme(n))
            theme_menu.addAction(act)
            theme_group.addAction(act)
        theme_menu.addSeparator()
        act_custom = QAction("自定义颜色…", theme_menu)
        act_custom.triggered.connect(self._on_custom_theme)
        theme_menu.addAction(act_custom)

        # 字体
        font_menu = parent.addMenu("字体")
        font_group = QActionGroup(parent)
        act_default = QAction("默认", parent, checkable=True)
        act_default.setChecked(self.font_key == "默认")
        act_default.triggered.connect(lambda: self.set_font("默认"))
        font_menu.addAction(act_default)
        font_group.addAction(act_default)
        if self._custom_family:
            act_c = QAction(self._custom_family, parent, checkable=True)
            act_c.setChecked(self.font_key == self._custom_family)
            act_c.triggered.connect(
                lambda: self.set_font(self._custom_family))
            font_menu.addAction(act_c)
            font_group.addAction(act_c)
        font_menu.addSeparator()
        act_browse = QAction("浏览字体文件…", parent)
        act_browse.triggered.connect(self._on_browse_font)
        font_menu.addAction(act_browse)

        # 字号
        fsize_menu = parent.addMenu("字号")
        fsize_group = QActionGroup(parent)
        for label, sz in FSIZE_OPTIONS:
            act = QAction(label, parent, checkable=True)
            act.setChecked(sz == self.font_size)
            act.triggered.connect(
                lambda _=False, s=sz: self.set_font_size(s))
            fsize_menu.addAction(act)
            fsize_group.addAction(act)

        parent.addSeparator()

        # 开机自启动
        act_auto = QAction("开机自启动", parent, checkable=True)
        act_auto.setChecked(self.auto_start)
        act_auto.toggled.connect(self._on_toggle_autostart)
        parent.addAction(act_auto)

        # =================================================== 菜单回调
    def _on_toggle_kb(self, checked):
        self.kb_enabled = checked
        self.settings.setValue("kb_enabled", checked)
        if not checked:
            self._kb_mods.clear()
            self._kb_pending_mods.clear()
            self._kb_pressed_times.clear()
            self.cards = [c for c in self.cards if c["kind"] != "kb"]
            self._update_card_layout()

    def _on_toggle_mouse(self, checked):
        self.mouse_enabled = checked
        self.settings.setValue("mouse_enabled", checked)
        if not checked:
            self.cards = [c for c in self.cards if c["kind"] != "mouse"]
            self._update_card_layout()

    def _on_toggle_autostart(self, checked):
        self.auto_start = checked
        self.settings.setValue("auto_start", checked)
        self._apply_auto_start()

    def _current_theme(self):
        return {
            "kb_text": self.kb_text_color,
            "ms_text": self.ms_text_color,
            "kb_bg": self.kb_bg_color,
            "ms_bg": self.ms_bg_color,
        }

    def _on_custom_theme(self):
        dlg = ThemeDialog(
            self, self._current_theme(), self._resolve_font_family(),
            self.font_size, self.card_size)
        if dlg.exec_() == QDialog.Accepted:
            self._custom_palette = dlg.result_theme()
            self.apply_theme("自定义")
        dlg.deleteLater()

    def _on_browse_font(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择字体文件", "",
            "字体文件 (*.ttf *.otf *.ttc);;所有文件 (*)")
        if not path:
            return
        family = self._load_custom_font(path)
        if not family:
            QMessageBox.warning(self, "加载失败",
                                "无法加载该字体文件，请确认格式正确。")
            return
        self._custom_family = family
        self.settings.setValue("custom_font_path", path)
        self.set_font(family)

    # =================================================== 强制置顶
    def _enforce_topmost(self):
        if not self.isVisible():
            return
        try:
            if sys.platform == "win32":
                import ctypes
                user32 = ctypes.windll.user32
                hwnd = int(self.winId())
                GWL_EXSTYLE = -20
                WS_EX_TOPMOST = 0x00000008
                ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                if not (ex & WS_EX_TOPMOST):
                    HWND_TOPMOST = -1
                    SWP_NOSIZE = 0x0001
                    SWP_NOMOVE = 0x0002
                    SWP_NOACTIVATE = 0x0010
                    user32.SetWindowPos(
                        hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                        SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
            else:
                self.raise_()
        except Exception:
            pass

    # =================================================== 字体
    def _load_custom_font(self, path):
        try:
            fid = QFontDatabase.addApplicationFont(path)
            if fid < 0:
                return None
            fams = QFontDatabase.applicationFontFamilies(fid)
            return fams[0] if fams else None
        except Exception:
            return None

    def _resolve_font_family(self):
        if self.font_key == "默认":
            return "Microsoft YaHei"
        if self._custom_family and self.font_key == self._custom_family:
            return self._custom_family
        return "Microsoft YaHei"

    def _make_font(self):
        f = QFont(self._resolve_font_family())
        f.setPixelSize(max(8, int(round(self.font_size * 1.33))))
        f.setBold(True)
        return f

    # =================================================== 边界限制
    def _clamp_to_screen(self, ref_pos=None):
        if ref_pos is not None:
            screen = QApplication.screenAt(ref_pos)
        else:
            screen = QApplication.screenAt(self.frameGeometry().center())
        if screen is None:
            screen = QApplication.primaryScreen()
        avail = screen.availableGeometry()

        w, h = self.width(), self.height()
        L, T = avail.left(), avail.top()
        R, B = avail.right(), avail.bottom()

        # 拖动是唯一的位置调整入口，靠近屏幕边缘时保留完整的圆环抓手。
        margin = math.ceil((RING_R + RING_HIT_PAD) * self.scale)
        min_x = L + margin - w // 2
        max_x = R + 1 - margin - w // 2
        min_y = T + margin - h // 2
        max_y = B + 1 - margin - h // 2

        nx = max(min_x, min(self.x(), max_x))
        ny = max(min_y, min(self.y(), max_y))
        if nx != self.x() or ny != self.y():
            self.move(nx, ny)

    # =================================================== 系统托盘
    def _app_icon(self):
        """托盘优先用多尺寸 ICO，小图标可以直接选用原生尺寸。"""
        for name in ("ips.ico", "ips.png", "icon.png"):
            path = os.path.join(BASE_DIR, name)
            if os.path.exists(path):
                ico = QIcon(path)
                if not ico.isNull():
                    return ico
        return None

    def _make_tray_icon(self):
        ico = self._app_icon()
        if ico is not None:
            return ico
        pm = QPixmap(64, 64)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(0x3A, 0x5A, 0xB0), 5))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(9, 9, 46, 46)
        p.end()
        return QIcon(pm)

    def build_tray(self):
        self.tray = None
        self._tray_menu = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = self.windowIcon()
        if icon.isNull():
            icon = self._make_tray_icon()
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("InputShow · 键鼠显示与中英切换")

        # 托盘菜单常驻同一个 QMenu，每次弹出前重建：否则热键文字、勾选状态会
        # 停留在启动时的旧值（典型表现就是改了热键仍显示默认组合）。
        self._tray_menu = QMenu(self)
        self._tray_menu.aboutToShow.connect(self._rebuild_tray_menu)
        self._rebuild_tray_menu()
        self.tray.setContextMenu(self._tray_menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _rebuild_tray_menu(self):
        menu = self._tray_menu
        if menu is None:
            return
        # clear() 只移除子菜单的入口，旧的 QMenu 及其全部动作仍归托盘所有。
        for action in menu.actions():
            submenu = action.menu()
            if submenu is not None:
                submenu.deleteLater()
        menu.clear()

        act_adjust = QAction("拖动模式", menu, checkable=True)
        act_adjust.setChecked(self.adjust_mode)
        act_adjust.toggled.connect(self.set_adjust_mode)
        menu.addAction(act_adjust)

        settings_menu = menu.addMenu("设置")
        self._populate_settings_menu(settings_menu)

        menu.addSeparator()

        act_show = QAction("显示 / 隐藏", menu)
        act_show.triggered.connect(self.toggle_visible)
        menu.addAction(act_show)

        menu.addSeparator()

        act_quit = QAction("退出", menu)
        act_quit.triggered.connect(QApplication.quit)
        menu.addAction(act_quit)

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.toggle_visible()

    # =================================================== 主题
    def apply_theme(self, name):
        theme = self._custom_palette if name == "自定义" else THEMES.get(name)
        if not theme:
            return
        if self._custom_palette:
            self.settings.setValue("custom_palette", self._custom_palette)
        self.theme_name = name
        self.kb_text_color = theme["kb_text"]
        self.ms_text_color = theme["ms_text"]
        self.kb_bg_color = theme["kb_bg"]
        self.ms_bg_color = theme["ms_bg"]
        self.settings.setValue("theme_name", name)
        self.settings.setValue("kb_text_color", self.kb_text_color)
        self.settings.setValue("ms_text_color", self.ms_text_color)
        self.settings.setValue("kb_bg_color", self.kb_bg_color)
        self.settings.setValue("ms_bg_color", self.ms_bg_color)
        self.update()

    # =================================================== 设置动作
    def set_kb_dur(self, s):
        self.kb_dur = s
        self.settings.setValue("kb_dur", s)
        if self.cards:
            self._on_anim_tick()

    def set_scale(self, v):
        old_center = self.geometry().center()
        self.scale = v
        self.settings.setValue("scale", v)
        new_w = int(BASE_W * v)
        new_h = int(BASE_H * v)
        self.setFixedSize(new_w, new_h)
        self.move(old_center.x() - new_w // 2,
                                  old_center.y() - new_h // 2)
        self._clamp_to_screen()
        self._save_position()
        self._update_ring_cache()
        self._update_card_layout()

    def set_card_size(self, v):
        self.card_size = float(v)
        self.settings.setValue("card_size", v)
        self._update_card_layout()

    def set_font(self, key):
        self.font_key = key
        self.settings.setValue("font_key", key)
        self._update_card_layout()

    def set_font_size(self, sz):
        self.font_size = int(sz)
        self.settings.setValue("font_size", int(sz))
        self._update_card_layout()

    def set_fps(self, v):
        self.fps = int(v)
        self.settings.setValue("fps", int(v))
        self.anim_timer.setInterval(max(8, int(1000 / self.fps)))

    def _apply_auto_start(self):
        if sys.platform != "win32":
            return
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE)
            if self.auto_start:
                if getattr(sys, "frozen", False):
                    exe = sys.executable
                else:
                    exe = os.path.abspath(sys.argv[0])
                winreg.SetValueEx(key, "BlueFatFishPet", 0,
                                  winreg.REG_SZ, f'"{exe}"')
            else:
                try:
                    winreg.DeleteValue(key, "BlueFatFishPet")
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
        except Exception:
            pass

    def toggle_visible(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self._update_ring_cache()
            self._enforce_topmost()

    def _on_external_show(self):
        """另一个实例启动时，把本实例叫到前台。"""
        self._clamp_to_screen()
        self.show()
        self._update_ring_cache()
        self._enforce_topmost()

    # =================================================== 事件
    def showEvent(self, event):
        super().showEvent(event)
        self._overlay_visible = True
        self._topmost_timer.start()

    def hideEvent(self, event):
        self._overlay_visible = False
        self.anim_timer.stop()
        self._wake_timer.stop()
        self._topmost_timer.stop()
        self._right_press_in_ring = False
        self._ring_hover = self._hover_requested = False
        self._kb_mods.clear()
        self._kb_pending_mods.clear()
        self._kb_pressed_times.clear()
        self.cards.clear()
        self.show_ring = True
        self._refresh_mask()
        super().hideEvent(event)

    def nativeEvent(self, event_type, message):
        """接收第二个实例投递的“显示窗口”消息。"""
        try:
            if bytes(event_type) == b"windows_generic_MSG":
                msg = ctypes.cast(
                    int(message), ctypes.POINTER(wintypes.MSG)).contents
                if msg.message == SHOW_MESSAGE:
                    self._on_external_show()
                    return True, 0
        except Exception:
            pass
        return super().nativeEvent(event_type, message)

    def mousePressEvent(self, e):
        # 调整模式下才可能收到鼠标事件（掩码已限制可点区域）
        if not self.adjust_mode:
            return
        if e.button() == Qt.LeftButton:
            self._dragging = True
            self._drag_pos = (
                e.globalPos() - self.frameGeometry().topLeft())
            self.update()
            e.accept()

    def mouseMoveEvent(self, e):
        if (self.adjust_mode and self._dragging
                and self._drag_pos is not None):
            self.move(e.globalPos() - self._drag_pos)
            self._clamp_to_screen(e.globalPos())

    def mouseReleaseEvent(self, e):
        if self._dragging:
            self._dragging = False
            self._drag_pos = None
            self._clamp_to_screen()
            self._save_position()
            self.update()

    # =================================================== 卡片
    def _add_card(self, text, kind):
        if not self._overlay_visible:
            return
        now = time.monotonic()

        same_kind = [c for c in self.cards if c["kind"] == kind]
        if len(same_kind) >= MAX_VISIBLE:
            self.cards.remove(same_kind[0])

        card = {
            "text": text, "kind": kind, "start": now,
            "x": None, "y": None, "w": 0,
            "target_x": 0, "target_y": 0,
        }
        self.cards.append(card)
        self.last_activity = now
        self.show_ring = False
        self._update_card_layout()

    def _update_card_layout(self):
        """新增卡片或修改显示设置时，立即重排并中断静止等待。"""
        self._wake_timer.stop()
        if self.cards:
            self._relayout()
            if not self.anim_timer.isActive():
                self._last_tick = time.monotonic()
                self.anim_timer.start()
        else:
            self.anim_timer.stop()
            self.show_ring = True
        self._refresh_mask()
        self.update()

    def _relayout(self):
        if not self.cards:
            return
        f = self._make_font()
        fm = QFontMetrics(f)
        card_h = CARD_H * self.card_size
        card_pad = CARD_PAD * self.card_size

        kb_cards = [c for c in self.cards if c["kind"] == "kb"]
        ms_cards = [c for c in self.cards if c["kind"] == "mouse"]

        self._layout_row(kb_cards, fm, ROW_KB_Y, card_h, card_pad)
        self._layout_row(ms_cards, fm, ROW_MS_Y, card_h, card_pad)

    def _layout_row(self, cards, fm, row_center_y, card_h, card_pad):
        if not cards:
            return
        widths = [fm.horizontalAdvance(c["text"]) + card_pad
                       for c in cards]
        total = sum(widths) + CARD_GAP * (len(widths) - 1)
        x = (BASE_W - total) / 2
        for c, w in zip(cards, widths):
            c["w"] = w
            c["target_x"] = x
            c["target_y"] = row_center_y - card_h / 2
            if c["x"] is None:
                if c["kind"] == "kb":
                    c["x"] = BASE_W + SLIDE_IN_DIST
                    c["y"] = c["target_y"]
                else:
                    c["x"] = x
                    c["y"] = BASE_H + SLIDE_IN_DIST
            x += w + CARD_GAP

    def _wait_for_frame(self, seconds):
        self.anim_timer.stop()
        self._wake_timer.start(max(1, math.ceil(seconds * 1000)))

    def _on_anim_tick(self):
        now = time.monotonic()
        dt = now - self._last_tick
        self._last_tick = now

        # 卡片按加入时间排列，最早的一张决定何时需要淡出。
        expired = False
        while self.cards and now - self.cards[0]["start"] >= self.kb_dur:
            self.cards.pop(0)
            expired = True
        if expired:
            self._relayout()

        if not self.cards:
            if expired:
                self._refresh_mask()
            delay = self.last_activity + IDLE_RING_DELAY - now
            if delay > 0:
                self._wait_for_frame(delay)
            else:
                self.anim_timer.stop()
                self._wake_timer.stop()
                self.show_ring = True
            self.update()
            return

        k = 1 - math.exp(-dt / 0.055)
        moved = False
        moving = False
        for c in self.cards:
            for axis, target in (("x", "target_x"), ("y", "target_y")):
                delta = c[target] - c[axis]
                if not delta:
                    continue
                moved = True
                # 小于十分之一逻辑像素时归位，避免指数逼近导致永久刷新。
                if abs(delta) < 0.1:
                    c[axis] = c[target]
                else:
                    c[axis] += delta * k
                    moving = True

        if moved or expired:
            self._refresh_mask()

        until_fade = self.cards[0]["start"] + self.kb_dur - FADE_OUT - now
        fading_in = now - self.cards[-1]["start"] < FADE_IN
        if not moving and not fading_in and until_fade > 0:
            self._wait_for_frame(until_fade)
        elif not self.anim_timer.isActive():
            self._wake_timer.stop()
            self.anim_timer.start()
        self.update()

    # =================================================== 绘制
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.scale, self.scale)

        p.fillRect(QRectF(0, 0, BASE_W, BASE_H), QColor(0, 0, 0, 1))

        cx, cy = BASE_W / 2, BASE_H / 2

        if self.cards:
            self._draw_cards(p, time.monotonic())
        elif self.show_ring or self.adjust_mode or self._ring_hover:
            self._draw_ring(p, cx, cy,
                            highlight=self._dragging or self._ring_hover)

        if self.adjust_mode:
            p.setPen(QPen(C_ADJUST_BORDER, 2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy),
                                     RING_R + 6, RING_R + 6)

        p.end()

    def _draw_ring(self, p, cx, cy, highlight=False):
        if highlight:
            col = QColor(C_RING_HOVER)
            col.setAlpha(255)
            p.setPen(QPen(col, 3.0))
        else:
            col = QColor(C_RING)
            col.setAlpha(190)
            p.setPen(QPen(col, 2.2))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, cy), RING_R, RING_R)

    def _draw_cards(self, p, now):
        f = self._make_font()
        kb_col = QColor(self.kb_text_color)
        ms_col = QColor(self.ms_text_color)
        kb_bg = QColor(self.kb_bg_color)
        ms_bg = QColor(self.ms_bg_color)
        kb_edge = _card_edge(kb_col, True, self.theme_name)
        ms_edge = _card_edge(ms_col, False, self.theme_name)

        card_h = CARD_H * self.card_size
        radius = CARD_RADIUS * self.card_size
        pen_w = CARD_PEN_W * self.card_size

        for c in self.cards:
            age = now - c["start"]

            slide_x = 0.0
            slide_y = 0.0
            if age < FADE_IN:
                t = age / FADE_IN
                a = t
                scale_anim = 0.88 + 0.12 * t
            elif age > self.kb_dur - FADE_OUT:
                t = (age - (self.kb_dur - FADE_OUT)) / FADE_OUT
                t = max(0.0, min(1.0, t))
                # 关键：先淡出、后滑出。若两者同时进行，卡片还没淡到看不见
                # 就已经被窗口边缘切掉一块（鼠标卡片往上滑时尤其明显），
                # 看起来像被"裁断"。这里让透明度在 t=0.6 前就归零，滑出位移
                # 从 t=0.4 才开始，于是淡出全程卡片都是完整可见的。
                a = max(0.0, 1.0 - t / 0.6)
                scale_anim = 1.0 - 0.18 * min(1.0, t / 0.6)
                slide_t = max(0.0, (t - 0.4) / 0.6)
                if c["kind"] == "kb":
                    slide_x = -SLIDE_OUT_DIST * slide_t
                else:
                    slide_y = -SLIDE_OUT_DIST * slide_t
            else:
                a = 1.0
                scale_anim = 1.0

            if c["kind"] == "mouse":
                edge, fill, tcol = ms_edge, ms_bg, ms_col
            else:
                edge, fill, tcol = kb_edge, kb_bg, kb_col

            w = c["w"]
            x = c["x"] + slide_x
            y = c["y"] + slide_y

            p.save()
            p.setOpacity(a)
            p.translate(x + w / 2, y + card_h / 2)
            p.scale(scale_anim, scale_anim)
            p.translate(-(x + w / 2), -(y + card_h / 2))
            p.setPen(QPen(edge, pen_w))
            p.setBrush(fill)
            p.drawRoundedRect(QRectF(x, y, w, card_h), radius, radius)
            p.setFont(f)
            p.setPen(tcol)
            p.drawText(QRectF(x, y, w, card_h),
                       Qt.AlignHCenter | Qt.AlignVCenter, c["text"])
            p.restore()

    # =================================================== 键盘监听
    def _start_kb_listener(self):
        try:
            from pynput import keyboard
        except Exception:
            return

        # 注意：Windows 上左/右修饰键是各自独立的虚拟键码，pynput 会分别上报
        # Key.alt_l(164) / Key.alt_r(165) / Key.ctrl_l(162) / Key.ctrl_r(163) /
        # Key.shift(160) / Key.shift_r(161)。只映射 Key.alt(18) 这类"通用"名会
        # 导致真实按键落空（左 Alt 就是这样丢的），所以两边都要列全。
        MOD = {
            keyboard.Key.ctrl: "Ctrl", keyboard.Key.ctrl_l: "Ctrl",
            keyboard.Key.ctrl_r: "Ctrl",
            keyboard.Key.shift: "Shift", keyboard.Key.shift_l: "Shift",
            keyboard.Key.shift_r: "Shift",
            keyboard.Key.alt: "Alt", keyboard.Key.alt_l: "Alt",
            keyboard.Key.alt_r: "Alt", keyboard.Key.alt_gr: "Alt",
            keyboard.Key.cmd: "Win", keyboard.Key.cmd_l: "Win",
            keyboard.Key.cmd_r: "Win",
        }
        NAMED = {
            keyboard.Key.enter: "Enter", keyboard.Key.tab: "Tab",
            keyboard.Key.space: "Space",
            keyboard.Key.backspace: "Backspace",
            keyboard.Key.delete: "Del", keyboard.Key.home: "Home",
            keyboard.Key.end: "End",
            keyboard.Key.page_up: "PgUp",
            keyboard.Key.page_down: "PgDn",
            keyboard.Key.insert: "Ins", keyboard.Key.esc: "Esc",
            keyboard.Key.up: "↑", keyboard.Key.down: "↓",
            keyboard.Key.left: "←", keyboard.Key.right: "→",
            keyboard.Key.caps_lock: "Caps",
            keyboard.Key.num_lock: "Num",
            keyboard.Key.scroll_lock: "Scroll",
            keyboard.Key.print_screen: "PrtSc",
            keyboard.Key.pause: "Pause",
            keyboard.Key.menu: "Menu",
            keyboard.Key.media_volume_up: "音量+",
            keyboard.Key.media_volume_down: "音量-",
            keyboard.Key.media_volume_mute: "静音",
            keyboard.Key.media_play_pause: "播放/暂停",
            keyboard.Key.media_next: "下一曲",
            keyboard.Key.media_previous: "上一曲",
            keyboard.Key.media_stop: "停止",
        }
        for i in range(1, 25):
            k = getattr(keyboard.Key, f"f{i}", None)
            if k is not None:
                NAMED[k] = f"F{i}"

        def _label_from_keycode(kc):
            v = getattr(kc, "char", None)
            if isinstance(v, str) and len(v) >= 1:
                ch = v[0]
                if ch.isprintable() and 32 <= ord(ch) < 128:
                    return "Space" if ch == " " else ch.upper()
            vk = getattr(kc, "vk", None)
            if isinstance(vk, int):
                if 48 <= vk <= 57:
                    return chr(vk)
                if 65 <= vk <= 90:
                    return chr(vk)
            return None

        def _format_duration(text, dur):
            if abs(dur - round(dur)) < 0.1:
                return f"{text}*{int(round(dur))}s"
            return f"{text}*{dur:.1f}s"

        def _is_stuck(label):
            prev = self._kb_pressed_times.get(label)
            if prev is None:
                return False
            if isinstance(prev, float):
                return time.monotonic() - prev > KEY_STUCK_TIMEOUT
            return False

        def on_press(key):
            try:
                if self._ime_hotkey_hit(key):
                    # 组合已被切换提示替代，松开时不再逐个弹出 Ctrl / Shift / Alt。
                    self._kb_pending_mods.clear()
                    return
                if not self._overlay_visible or not self.kb_enabled:
                    return
                if isinstance(key, keyboard.Key) and key in MOD:
                    label = MOD[key]
                    self._kb_mods.add(label)
                    self._kb_pending_mods.add(label)
                    if (label in self._kb_pressed_times
                            and not _is_stuck(label)):
                        return
                    self._kb_pressed_times[label] = time.monotonic()
                    return

                if isinstance(key, keyboard.Key):
                    lab = NAMED.get(key)
                else:
                    lab = _label_from_keycode(key)
                if not lab:
                    return

                if (lab in self._kb_pressed_times
                        and not _is_stuck(lab)):
                    return

                has_mods = bool(self._kb_mods)
                self._kb_pending_mods.clear()

                if has_mods:
                    self._kb_pressed_times[lab] = None
                    parts = [m for m in ("Ctrl", "Alt", "Shift", "Win")
                                              if m in self._kb_mods]
                    text = "+".join(parts + [lab])
                else:
                    self._kb_pressed_times[lab] = time.monotonic()
                    text = lab

                self.card_signal.emit(text, "kb")
            except Exception:
                pass

        def on_release(key):
            try:
                self._ime_hotkey_release(key)
                if not self._overlay_visible or not self.kb_enabled:
                    return
                if isinstance(key, keyboard.Key) and key in MOD:
                    label = MOD[key]
                    self._kb_mods.discard(label)
                    was_pending = label in self._kb_pending_mods
                    self._kb_pending_mods.discard(label)
                    start = self._kb_pressed_times.pop(label, None)
                    if was_pending and isinstance(start, float):
                        dur = time.monotonic() - start
                        if dur >= LONG_PRESS_THRESHOLD:
                            self.card_signal.emit(
                                _format_duration(label, dur), "kb")
                        else:
                            self.card_signal.emit(label, "kb")
                    return

                if isinstance(key, keyboard.Key):
                    lab = NAMED.get(key)
                else:
                    lab = _label_from_keycode(key)
                if not lab:
                    return

                start = self._kb_pressed_times.pop(lab, None)
                if isinstance(start, float):
                    dur = time.monotonic() - start
                    if dur >= LONG_PRESS_THRESHOLD:
                        self.card_signal.emit(
                            _format_duration(lab, dur), "kb")
            except Exception:
                pass

        try:
            self._kb_listener = keyboard.Listener(
                on_press=on_press, on_release=on_release, daemon=True)
            self._kb_listener.start()
        except Exception:
            self._kb_listener = None

    # =================================================== 中/英切换热键
    IME_MODIFIER_VKS = (0xA2, 0xA3, 0xA0, 0xA1, 0xA4, 0xA5, 0x5B, 0x5C)

    def _key_vk(self, key):
        vk = getattr(key, "vk", None)
        if vk is None:
            vk = getattr(getattr(key, "value", None), "vk", None)
        return vk

    def _mods_now(self):
        """当前按住的修饰键（问系统要，跟按键显示开关无关）。"""
        try:
            import ctypes as _ct
            u = _ct.windll.user32
            parts = []
            if u.GetAsyncKeyState(0x11) & 0x8000:
                parts.append("ctrl")
            if u.GetAsyncKeyState(0x10) & 0x8000:
                parts.append("shift")
            if u.GetAsyncKeyState(0x12) & 0x8000:
                parts.append("alt")
            if (u.GetAsyncKeyState(0x5B) | u.GetAsyncKeyState(0x5C)) & 0x8000:
                parts.append("win")
            return "+".join(parts)
        except Exception:
            return ""

    def _ime_hotkey_hit(self, key):
        """pynput 全局钩子的入口：负责录制热键与触发切换。"""
        if ime_mode is None:
            return False
        vk = self._key_vk(key)
        if vk is None or vk in self.IME_MODIFIER_VKS:
            return False

        if self._ime_capture:
            if vk == 0x1B:      # Esc 取消录制，否则会一直停留在"等待按键"
                self._ime_capture = False
                self._ime_log("capture cancelled by esc")
                self.card_signal.emit("已取消", "kb")
                self.ime_capture_state.emit("cancelled")
                return True
            mods = self._mods_now()
            if not mods:
                return False
            self._ime_capture = False
            # QSettings / QTimer 不是线程安全的，交给 GUI 线程落盘与停表
            self.ime_captured_signal.emit(int(vk), mods)
            return True

        if not self.ime_hotkey_enabled:
            return False
        if vk != self.ime_hotkey_vk:
            return False
        if self._mods_now() != self.ime_hotkey_mods:
            return False
        if self._ime_holding:
            # 按住不放时系统会连发 keydown，只认第一次；但如果其实已经松手
            # （释放事件可能没送到），这里自愈，否则热键会永久失效。
            still_down = False
            try:
                import ctypes as _ct
                still_down = bool(_ct.windll.user32.GetAsyncKeyState(vk) & 0x8000)
            except Exception:
                still_down = False
            if still_down:
                return True
            self._ime_holding = False
        self._ime_holding = True
        self._ime_last_trigger = time.time()
        # 切换要跨进程 SendMessage + 等待复读，绝不能放在 pynput 的键盘钩子线程里：
        # 低层钩子超时会被系统直接摘掉，之后按键显示和热键都失灵。
        # _ime_switch 内部会另起线程，这里只做一次入队。
        self._ime_switch(show_card=True)
        return True

    def _ime_hotkey_release(self, key):
        vk = self._key_vk(key)
        if vk is not None and vk == self.ime_hotkey_vk:
            self._ime_holding = False

    def _vk_name(self, vk):
        names = {
            0x08: "Backspace", 0x09: "Tab", 0x0D: "Enter", 0x13: "Pause",
            0x14: "Caps", 0x1B: "Esc", 0x20: "Space", 0x21: "PgUp",
            0x22: "PgDn", 0x23: "End", 0x24: "Home", 0x25: "←",
            0x26: "↑", 0x27: "→", 0x28: "↓", 0x2D: "Ins", 0x2E: "Del",
            0x90: "Num", 0x91: "Scroll",
        }
        if vk in names:
            return names[vk]
        if 0x70 <= vk <= 0x87:
            return "F%d" % (vk - 0x6F)
        if 48 <= vk <= 57 or 65 <= vk <= 90:
            return chr(vk)
        if 0x60 <= vk <= 0x69:
            return "Num%d" % (vk - 0x60)
        return "VK%d" % vk

    def _ime_hotkey_text(self):
        names = {"ctrl": "Ctrl", "shift": "Shift", "alt": "Alt", "win": "Win"}
        parts = [names.get(m, m) for m in self.ime_hotkey_mods.split("+") if m]
        return "+".join(parts + [self._vk_name(self.ime_hotkey_vk)])

    def _ime_start_capture(self):
        self._ime_capture = True
        self._ime_capture_timer.start(6000)
        self._ime_log("capture start, waiting for combo")
        self.card_signal.emit("请按组合键", "kb")
        self.ime_capture_state.emit("started")

    def _ime_capture_timeout(self):
        if self._ime_capture:
            self._ime_capture = False
            self._ime_log("capture timeout")
            self.card_signal.emit("未捕获到组合键", "kb")
            self.ime_capture_state.emit("timeout")

    def cancel_ime_capture(self):
        """取消正在进行的录制（GUI 线程调用）。"""
        if not self._ime_capture:
            return
        self._ime_capture = False
        self._ime_capture_timer.stop()
        self.ime_capture_state.emit("cancelled")

    def set_ime_hotkey(self, vk, mods, show_card=False):
        self.ime_hotkey_vk = int(vk)
        self.ime_hotkey_mods = str(mods)
        self.settings.setValue("ime_hotkey_vk", self.ime_hotkey_vk)
        self.settings.setValue("ime_hotkey_mods", self.ime_hotkey_mods)
        self.settings.sync()
        self._ime_log("hotkey -> vk=%d mods=%s"
                      % (self.ime_hotkey_vk, self.ime_hotkey_mods))
        if show_card:
            self.card_signal.emit("已设为 " + self._ime_hotkey_text(), "kb")

    def _on_ime_captured(self, vk, mods):
        self._ime_capture_timer.stop()
        self.set_ime_hotkey(vk, mods, show_card=True)
        self.ime_capture_state.emit("ok")

    def _ime_switch(self, show_card=True):
        """切一次中/英。放到后台线程执行，避免卡住 UI 或键盘钩子。"""
        if self._ime_switching:
            return
        self._ime_switching = True
        threading.Thread(
            target=self._ime_switch_worker,
            args=(show_card,), daemon=True).start()

    def _ime_switch_worker(self, show_card):
        try:
            state = None
            try:
                state = ime_mode.toggle() if ime_mode is not None else None
            except Exception as exc:
                self._ime_log("toggle exception: %r" % (exc,))
            self._ime_log("switch -> %r  %s" % (
                state,
                getattr(ime_mode, "last_info", "") if ime_mode else ""))
            if show_card:
                if state == "zh":
                    self.card_signal.emit("中文", "kb")
                elif state == "en":
                    self.card_signal.emit("英文", "kb")
                elif getattr(ime_mode, "last_info", {}).get("reason") == "unsupported-layout":
                    self.card_signal.emit("请先选择中文输入法", "kb")
                else:
                    self.card_signal.emit("中英切换失败", "kb")
        finally:
            self._ime_switching = False

    def _ime_log(self, msg):
        try:
            base = BASE_DIR
            if getattr(sys, "frozen", False):
                base = os.path.dirname(os.path.abspath(sys.executable))
            path = os.path.join(base, "ime_hotkey.log")
            with open(path, "a", encoding="utf-8") as fh:
                fh.write("%s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
        except Exception:
            pass

    def _on_toggle_ime_hotkey(self, on):
        self.ime_hotkey_enabled = bool(on)
        self.settings.setValue("ime_hotkey_enabled", self.ime_hotkey_enabled)

    def _start_mouse_listener(self):
        try:
            from pynput import mouse
        except Exception:
            return

        BUTTON_NAME = {
            mouse.Button.left: "左键",
            mouse.Button.right: "右键",
            mouse.Button.middle: "中键",
        }

        def _in_ring(gx, gy):
            cx, cy = self._ring_center_global
            r = self._ring_radius_global
            dx = gx - cx
            dy = gy - cy
            return dx * dx + dy * dy <= r * r

        def on_click(x, y, button, pressed):
            try:
                if not self._overlay_visible:
                    return
                # 右键：按下时在圆环内记一笔，抬起时弹菜单；
                # 同时和左键/中键一样显示卡片，不再直接 return 掉。
                if button == mouse.Button.right:
                    if pressed:
                        self._right_press_in_ring = _in_ring(x, y)
                    else:
                        was_in = getattr(
                            self, "_right_press_in_ring", False)
                        self._right_press_in_ring = False
                        if was_in:
                            self.show_menu_signal.emit(
                                int(x), int(y))

                if not pressed:
                    return
                if not self.mouse_enabled:
                    return
                name = BUTTON_NAME.get(button)
                if name is None:
                    return
                self.card_signal.emit(name, "mouse")
            except Exception:
                pass

        def on_scroll(x, y, dx, dy):
            try:
                if not self._overlay_visible or not self.mouse_enabled:
                    return
                if dy > 0:
                    self.card_signal.emit("滚轮↑", "mouse")
                elif dy < 0:
                    self.card_signal.emit("滚轮↓", "mouse")
            except Exception:
                pass

        def on_move(x, y):
            try:
                if not self._overlay_visible:
                    return
                h = _in_ring(x, y)
                # 钩子线程不调用 QWidget。按上次已发送的状态去重，
                # 即使 GUI 尚未处理进入事件，也不会吞掉紧随其后的离开。
                if h != self._hover_requested:
                    self._hover_requested = h
                    self.hover_signal.emit(h)
            except Exception:
                pass

        try:
            self._mouse_listener = mouse.Listener(
                on_click=on_click, on_scroll=on_scroll,
                on_move=on_move, daemon=True)
            self._mouse_listener.start()
        except Exception:
            self._mouse_listener = None


# ==========================================================
#  单实例
# ==========================================================
def main():
    # 先抢单实例锁再创建 QApplication：第二个实例无需加载 Qt 即可退出。
    if not _acquire_instance():
        sys.exit(0)

    app = QApplication(sys.argv)
    app.setApplicationName("输入显示")
    app.setQuitOnLastWindowClosed(False)
    f = QFont()
    f.setFamilies(["Noto Sans CJK SC", "WenQuanYi Micro Hei",
                   "Microsoft YaHei", "PingFang SC", "sans-serif"])
    app.setFont(f)

    pet = InputPet()
    pet.show()
    pet._update_ring_cache()
    pet._enforce_topmost()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
