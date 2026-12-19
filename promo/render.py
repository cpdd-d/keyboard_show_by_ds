"""Build the desktop recording and separately framed phone edit from local media."""

import math
import os
import subprocess
import sys
import tempfile
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "promo" / "work"
WORK.mkdir(exist_ok=True)
OUT = ROOT / "dist" / "InputShow"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
import imageio_ffmpeg
from PyQt5.QtCore import QPointF, QRectF, QSettings, Qt
from PyQt5.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PyQt5.QtWidgets import QApplication, QMenu, QPushButton

import main

FF = imageio_ffmpeg.get_ffmpeg_exe()
MEDIA = Path(os.getenv("INPUTSHOW_MEDIA", WORK / "inputs"))
CLIPS = [MEDIA / name for name in ("blender.mp4", "keys.mp4", "drag.mp4")]
SCREEN = MEDIA / "pinyin.png"
FPS, W, H = 30, 1920, 1080
INK, ICE, GOLD, PALE = "#212329", "#FEFDFA", "#FFD270", "#B9C5D4"
BLUE, LIME, PAPER = "#3255D2", "#8ADDC1", "#F5F2E9"
CN, CJK, LAT, MONO = "Noto Sans SC Black", "Noto Sans SC", "Segoe UI", "Consolas"
app = QApplication([])
app.setFont(QFont("Microsoft YaHei UI", 10))
P = QPointF
R = QRectF


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ease(t):
    return 1 - (1 - max(0.0, min(1.0, t))) ** 4


def rgba(c, a):
    color = QColor(c)
    color.setAlphaF(max(0.0, min(1.0, a)))
    return color


def grad(x, y, xx, yy, *colors):
    g = QLinearGradient(x, y, xx, yy)
    for i, c in enumerate(colors):
        g.setColorAt(i / (len(colors) - 1), QColor(c))
    return g


def canvas(w=W, h=H, fill=None):
    image = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor(fill) if fill else Qt.transparent)
    return image


def painter(img):
    p = QPainter(img)
    p.setRenderHints(
        QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform
    )
    return p


def rect(p, x, y, w, h, r, fill=None, stroke=None, pen=1):
    p.setPen(QPen(QColor(stroke), pen) if stroke else Qt.NoPen)
    p.setBrush((QColor(fill) if isinstance(fill, str) else fill) if fill else Qt.NoBrush)
    p.drawRoundedRect(R(x, y, w, h), r, r)


def line(p, x, y, xx, yy, c, width=2):
    p.setPen(QPen(QColor(c), width, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(P(x, y), P(xx, yy))


def circle(p, x, y, r, fill=None, edge=None, pen=1):
    p.setPen(QPen(QColor(edge), pen) if edge else Qt.NoPen)
    p.setBrush(QColor(fill) if fill else Qt.NoBrush)
    p.drawEllipse(P(x, y), r, r)


@lru_cache(None)
def font(family, sz, bold, space):
    f = QFont(family)
    f.setPixelSize(sz)
    if bold:
        f.setBold(True)
    f.setHintingPreference(QFont.PreferNoHinting)
    f.setLetterSpacing(QFont.AbsoluteSpacing, space)
    return f


def text(p, x, y, s, sz, c=ICE, face=CN, align=0, bold=False, space=0, maxw=None):
    f = font(face, sz, bold, space)
    m = QFontMetricsF(f)
    width = m.horizontalAdvance(s)
    if maxw and width > maxw:
        return text(p, x, y, s, int(sz * maxw / width), c, face, align, bold, space)
    p.setFont(f)
    p.setPen(QColor(c))
    p.drawText(P(x - width * align, y + (m.ascent() - m.descent()) / 2), s)
    return width


def rise(p, t, x, y, s, sz, c=ICE, face=CN, **opts):
    k = ease(t / 0.53)
    if k:
        p.save()
        p.setOpacity(p.opacity() * k)
        text(p, x, y + (1 - k) * 65, s, sz, c, face, **opts)
        p.restore()


def place(p, img, x, y, w, h=None, radius=0, src=None):
    src = src if src is not None else R(img.rect())
    h = h if h is not None else w * src.height() / src.width()
    dst = R(x, y, w, h)
    if radius:
        p.save()
        path = QPainterPath()
        path.addRoundedRect(dst, radius, radius)
        p.setClipPath(path)
    p.drawImage(dst, img, src)
    if radius:
        p.restore()
    return h


def pointer(p, x, y, s=1):
    p.save()
    p.translate(x, y)
    p.scale(s, s)
    p.setPen(QPen(QColor(INK), 3.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(QColor(ICE))
    p.drawPolygon(
        QPolygonF(
            P(*pt) for pt in [(0, 0), (7, 48), (19, 36), (31, 56), (40, 50), (28, 30), (45, 26)]
        )
    )
    p.restore()


def pulse(p, x, y, t, color=LIME, size=95):
    k = smooth(t / 0.52)
    if 0 < k < 1:
        circle(p, x, y, 10 + k * size, None, rgba(color, 1 - k), 7 * (1 - k) + 1)


def press(t, hold=0.17):
    return smooth(t / 0.073) * (1 - smooth((t - hold) / 0.115))


class UI:
    """Capture actual menu, hotkey dialog and card renderer without hooks or user preferences."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        settings = QSettings(self.tmp.name + "/preview.ini", QSettings.IniFormat)
        with (
            patch.object(main, "QSettings", return_value=settings),
            patch.multiple(
                main.InputPet,
                **{
                    k: lambda _: None
                    for k in (
                        "build_tray",
                        "_start_mouse_listener",
                        "_start_kb_listener",
                        "_apply_auto_start",
                    )
                },
            ),
        ):
            self.pet = main.InputPet()
        self.pet._ime_log = lambda _: None
        self.pet.setAttribute(Qt.WA_DontShowOnScreen)
        self.pet.show()
        self.menu = QMenu()
        self.pet._populate_settings_menu(self.menu)
        self.menu.resize(self.menu.sizeHint())
        self.menu_img = self.render(self.menu)
        dlg = self.dialog = main.HotkeyDialog(self.pet)
        self.default = self.render(dlg)
        btn = next(b for b in dlg.findChildren(QPushButton) if b.text() == "录制新组合键")
        self.btn = btn.geometry().center()
        btn.click()
        self.recording = self.render(dlg)
        self.pet._ime_capture = False
        self.pet._on_ime_captured(0x7B, "ctrl+shift+alt")
        self.changed = self.render(dlg)
        self.shot = QImage(str(SCREEN))
        if self.shot.isNull():
            raise FileNotFoundError(SCREEN)
        self.icon = QImage(str(ROOT / "ips.png"))
        self._cards = {}

    @staticmethod
    def render(widget):
        widget.ensurePolished()
        im = canvas(widget.width() * 3, widget.height() * 3)
        p = painter(im)
        p.scale(3, 3)
        widget.render(p)
        p.end()
        return im

    def card(self, theme, label, mouse=False):
        key = (theme, label, mouse)
        if key in self._cards:
            return self._cards[key]
        pet = self.pet
        pet.apply_theme(theme)
        pet.cards.clear()
        pet._add_card(label, "mouse" if mouse else "kb")
        c = pet.cards[0]
        c["x"] = c["y"] = 2
        im = canvas(math.ceil((c["w"] + 4) * 6), (main.CARD_H + 4) * 6)
        p = painter(im)
        p.scale(6, 6)
        pet._draw_cards(p, c["start"] + 0.5)
        p.end()
        self._cards[key] = im
        return im


class Clip:
    def __init__(self, clip, start, speed, crop, duration):
        if not CLIPS[clip].is_file():
            raise FileNotFoundError(CLIPS[clip])
        self.w, self.h, x, y = crop
        filt = f"crop={self.w}:{self.h}:{x}:{y},fps={FPS / speed}"
        self.proc = subprocess.Popen(
            [
                FF,
                "-loglevel",
                "error",
                "-ss",
                str(start),
                "-i",
                str(CLIPS[clip]),
                "-an",
                "-vf",
                filt,
                "-frames:v",
                str(round(duration * FPS)),
                "-f",
                "rawvideo",
                "-pix_fmt",
                "bgra",
                "pipe:1",
            ],
            stdout=subprocess.PIPE,
        )
        self.i = -1

    def get(self, t):
        idx = round(t * FPS)
        while self.i < idx:
            self.raw = self.proc.stdout.read(self.w * self.h * 4)
            if len(self.raw) != self.w * self.h * 4:
                raise RuntimeError("Incomplete recording frame")
            self.img = QImage(self.raw, self.w, self.h, QImage.Format_RGB32)
            self.i += 1
        return self.img

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
        self.proc.stdout.close()
        self.proc.wait()


def desk(p, dark=False):
    paper = "#23262B" if dark else PAPER
    p.fillRect(R(0, 0, W, H), QColor(paper))
    for j in range(32, H, 44):
        line(p, 0, j, W, j, rgba(ICE if dark else BLUE, 0.034 if dark else 0.067), 1)
    line(p, 54, 0, 54, H, rgba(GOLD if dark else "#E97964", 0.34), 2)


def scribble(p, x, y, w, t, color=BLUE):
    """The two imperfect pen strokes used to mark a hotkey."""
    k = ease(t / 0.55)
    if k <= 0:
        return
    p.save()
    p.setClipRect(R(x - 4, y - 40, (w + 12) * k, 88))
    path = QPainterPath(P(x, y))
    path.cubicTo(x + w * 0.34, y - 13, x + w * 0.62, y - 6, x + w, y - 6)
    path.quadTo(x + w * 0.81, y - 3, x + w * 0.65, y + 6)
    p.setPen(QPen(QColor(color), 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.restore()


def mark(p, x, y, w, h, t, c=GOLD):
    if t < 0:
        return
    p.save()
    p.translate(x, y)
    p.rotate(-4)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(c), 5, Qt.SolidLine, Qt.RoundCap))
    p.drawArc(R(-w / 2, -h / 2, w, h), 78 * 16, int(ease(t / 0.49) * 388 * 16))
    p.restore()


def title(p, t, a, b="", dark=False):
    color = ICE if dark else INK
    accent = GOLD if dark else BLUE
    sy = 313 if vertical else 131
    s = 78 if vertical else 79
    x = W / 2 - (23 if vertical else 0)
    if b:
        if vertical:
            rise(p, t + 0.16, x, sy, a, s, color, CN, align=0.5, maxw=899)
            rise(p, t + 0.08, x, sy + 110, b, s, accent, CN, align=0.5, maxw=887)
        else:
            wa = QFontMetricsF(font(CN, s, False, 0)).horizontalAdvance(a)
            wb = QFontMetricsF(font(CN, s, False, 0)).horizontalAdvance(b)
            x0 = (W - wa - wb) / 2
            rise(p, t + 0.14, x0, sy, a, s, color)
            rise(p, t + 0.07, x0 + wa, sy, b, s, accent)
            scribble(p, x0 + wa + 6, sy + 63, wb - 10, t - 0.25, accent)
    else:
        rise(p, t + 0.13, x, sy, a, s, color, CN, align=0.5, maxw=W - 200)


def sub(p, *rows):
    """Burned-in phrasing stays above the social app controls in portrait."""
    size = 51 if vertical else 50
    cy = 1460 if vertical else 974
    x = W / 2 - 24 if vertical else W / 2
    if len(rows) > 1 and not vertical:
        rows = ("  ".join(rows),)
    for i, s in enumerate(rows):
        y = cy + 80 * (i - (len(rows) - 1) / 2)
        width = QFontMetricsF(font(CJK, size, True, 0)).horizontalAdvance(s)
        limit = 878 if vertical else 1720
        width = min(width, limit)
        rect(p, x - width / 2 - 25, y - 39, width + 50, 80, 13, rgba("#111319", 0.95))
        text(p, x, y - 1, s, size, ICE, CJK, 0.5, True, maxw=limit)


def window(p, x, y, w, h, name, dark=True):
    # Minimal window chrome for UI excerpts, with only the document name.
    col = ICE if dark else INK
    rect(p, x + 9, y + 12, w, h, 18, rgba("#06090F", 0.16))
    rect(p, x, y, w, h, 18, "#1E2228" if dark else "#FAFAFA", rgba(col, 0.27), 2)
    line(p, x, y + 70, x + w, y + 70, rgba(col, 0.17))
    text(p, x + 34, y + 34, name, 31, col, CJK, bold=True, maxw=w - 225)
    for i in range(2):
        line(p, x + w - 121 + 60 * i, y + 33, x + w - 98 + 60 * i, y + 33, rgba(col, 0.6), 3)
    line(p, x + w - 50, y + 21, x + w - 50, y + 45, rgba(col, 0.6), 3)


def sticker(p, img, x, y, w, deg=0):
    p.save()
    p.translate(x, y)
    p.rotate(deg)
    h = w * img.height() / img.width()
    rect(p, -w / 2 - 11, -h / 2 - 8, w + 28, h + 28, 8, rgba(INK, 0.16))
    rect(p, -w / 2 - 12, -h / 2 - 12, w + 24, h + 24, 8, ICE)
    place(p, img, -w / 2, -h / 2, w)
    p.restore()


def cap(p, x, y, lab, w=185, h=125, pressed=0, fill=ICE):
    # Flat keycaps, sized for in-frame notation.
    r = h * 0.18
    rect(p, x - w / 2, y - h / 2 + 14, w, h, r, "#9C9D9C", INK, 4)
    rect(p, x - w / 2, y - h / 2 + pressed * 13, w, h, r, fill, INK, 4)
    text(p, x, y + pressed * 13 - 3, lab, round(0.48 * h), INK, LAT, 0.5, True, maxw=w - 24)


def card(p, x, y, value, t=1, theme="默认蓝橙", mouse=False, h=138):
    if t <= 0:
        return
    im = ui.card(theme, value, mouse)
    w = im.width() / im.height() * h
    k = ease(t / 0.24)
    p.save()
    p.setOpacity(k)
    place(p, im, x - w / 2 + (1 - k) * 230, y - h / 2, w)
    p.restore()


def opener(p, t):
    desk(p, True)
    title(p, t, "我把 F1 改成了", "中英切换键", True)
    w, h = (880, 652) if vertical else (1390, 570)
    x, y = (81, 623) if vertical else (265, 275)
    window(p, x, y, w, h, "随手记.txt")
    when = 0.56 if t < 2.66 else 2.66
    latin = t >= 2.66
    # Keystroke examples use the actual InputShow card renderer.
    ty = y + 193
    s = "记个快捷键"[: max(0, int((t - 0.69) * 5))]
    text(p, x + 65, ty, s, 65, ICE, CJK, bold=True)
    s2 = "Ctrl + S"[: max(0, int((t - 2.89) * 8))]
    text(p, x + 65, ty + 106, s2, 74, LIME, MONO, bold=True)
    if t % 0.86 < 0.56:
        f = font(MONO, 74, True, 0) if latin else font(CJK, 65, True, 0)
        px = x + 70 + QFontMetricsF(f).horizontalAdvance(s2 if latin else s)
        py = ty + (106 if latin else 0)
        line(p, px, py - 33, px, py + 33, ICE, 4)
    ky = y + h - 122
    kx = x + (209 if vertical else 274)
    cx = x + w - (225 if vertical else 302)
    cap(p, kx, ky, "F1", 182, 117, press(t - when, 0.22), GOLD)
    line(p, kx + 134, ky + 1, cx - 190, ky + 1, PALE, 4)
    for sign in (-1, 1):
        line(p, cx - 190, ky + 1, cx - 217, ky + sign * 18, PALE, 4)
    card(p, cx, ky, "英文" if latin else "中文", t - when - 0.08, theme="海盐")
    mark(p, cx, ky + 2, 303, 183, t - when - 0.4)
    if t < 2.48:
        sub(p, "我平时把任务栏藏起来，", "中英文全靠猜。")
    else:
        sub(p, "现在按一下，切完直接看这里。")


def blender(p, t):
    shot = clip.get(t)
    focus = smooth((t - 2.02) / 0.64)
    if vertical:
        desk(p, True)
        title(p, t, "最早写它，", "是为了录教程。", True)
        x, y, w, h = 0, 560, W, 741
        src = R(76 + 562 * focus, 0, 957 - 585 * focus, 657 - 402 * focus)
    else:
        x, y, w, h = 0, 0, W, H
        src = R(0 + 588 * focus, 0, 1040 - 590 * focus, 585 - 332 * focus)
    place(p, shot, x, y, w, h, src=src)
    if not vertical:
        p.fillRect(R(0, 0, 1000, 326), grad(0, 0, 1000, 0, rgba(INK, 0.93), rgba(INK, 0)))
        text(p, 84, 200, "最早写它，是为了录教程。", 54, ICE)
    if t > 2.56:
        mx = x + (838 - src.x()) * w / src.width()
        my = y + 56 * h / src.height()
        mark(p, mx, my, 332 if vertical else 408, 180 if vertical else 208, t - 2.57)
    if t < 2.35:
        sub(p, "刚才按的啥？")
    else:
        sub(p, "Shift 和 A 一起按，", "画面里就多了这张卡。")


def gameplay(p, t):
    shot = clip.get(t)
    place(p, shot, 0, 0, W, H, src=R(12, 132, 1270, 715))
    p.fillRect(R(0, 0, W, 300), grad(0, 0, 0, 300, rgba(INK, 0.78), rgba(INK, 0)))
    text(p, 85, 101, "顺便拿游戏试了一下", 52, ICE)
    # Enlarge the two rows from the same instant in the original recording.
    dst = R(1107, 79, 700, 330)
    place(p, shot, dst.x(), dst.y(), dst.width(), dst.height(), 15, R(995, 6, 234, 110))
    rect(p, dst.x(), dst.y(), dst.width(), dst.height(), 15, None, ICE, 4)
    if 1.44 < t < 2.55:
        mark(p, 1380, 184, 277, 157, t - 1.44)
    if t < 2.57:
        sub(p, "W 按了多久，松手就能看到。")
    else:
        sub(p, "下面那行是鼠标点击和滚轮。")


def wrong_mode(p, t):
    desk(p)
    title(p, t, "结果我自己最常用的，", "是切输入法。")
    window(p, 263, 294, 1394, 538, "记事本")
    text(p, 336, 446, "本来想打「你好」", 57, PALE, CJK)
    if t < 2.39:
        s = "nihao"[: int(max(0, t - 0.65) * 6)]
        a = text(p, 336, 615, s, 93, GOLD, MONO, bold=True)
        if t % 0.7 < 0.41:
            line(p, 341 + a, 570, 341 + a, 660, ICE, 4)
        scribble(p, 342, 684, a, t - 1.55, GOLD)
        sub(p, "有时候打了半天才发现，还是英文……")
    else:
        s = "你好"[: int(max(0, t - 2.87) * 3.2)]
        a = text(p, 336, 615, s, 90, LIME, CJK, bold=True)
        if t % 0.7 < 0.41:
            line(p, 344 + a, 570, 344 + a, 660, ICE, 4)
        card(p, 1338, 613, "中文", t - 2.47, "极光")
        sub(p, "所以我加了个提示，切完就知道了。")


def start_app(p, t):
    desk(p)
    title(p, t, "这个小工具叫 ", "InputShow")
    # A real program icon and its settings menu, with the two enabled items marked.
    tx, ty = (321, 822) if vertical else (538, 471)
    w = 187 if vertical else 226
    k = press(t - 0.94, 0.07) + press(t - 1.12, 0.08)
    place(p, ui.icon, tx - w / 2 + 4 * k, ty - w / 2 + 6 * k, w - 8 * k)
    text(p, tx, ty + w / 2 + 56, "inputshow.exe", 44, INK, MONO, 0.5, True)
    a = ease((t - 0.2) / 0.72)
    if t < 1.39:
        pointer(p, tx + 65 + 155 * (1 - a), ty + 45 + 144 * (1 - a), 1.45)
        pulse(p, tx + 65, ty + 45, t - 0.94, BLUE)
        pulse(p, tx + 65, ty + 45, t - 1.12, BLUE)
    else:
        if vertical:
            text(p, tx, ty + 262, "右键圆环", 42, BLUE, CJK, 0.5, True)
            text(p, tx, ty + 322, "打开设置 →", 41, BLUE, CJK, 0.5, True)
        else:
            text(p, tx, ty + 286, "右键圆环，打开设置 →", 43, BLUE, CJK, 0.5, True)
        mw = 388 if vertical else 426
        mx, my = (740, 920) if vertical else (1348, 554)
        k = ease((t - 1.39) / 0.34)
        p.save()
        p.setOpacity(k)
        sticker(p, ui.menu_img, mx, my + (1 - k) * 52, mw)
        mh = mw * ui.menu_img.height() / ui.menu_img.width()
        mark(p, mx, my - mh * 0.41, mw + 0.8 * 45, mh * 0.24, t - 2.32, BLUE)
        p.restore()
    if t < 2.45:
        sub(p, "打包成一个 exe，双击就能用。")
    else:
        sub(p, "只想显示按键的话，", "开到这里就够了。")


def pinyin(p, t):
    desk(p)
    title(p, t, "切换之前，", "我先关了默认切换键" if not vertical else "先关原来的切换键")
    x, y, w = (72, 638, 898) if vertical else (349, 335, 1220)
    src = R(0, 36, 521, 214)
    h = w * src.height() / src.width()
    text(p, x, y - 68, "Windows 设置  /  微软拼音  /  按键", 39, INK, CJK, bold=True, maxw=w)
    rect(p, x + 8, y + 11, w, h, 12, rgba(INK, 0.18))
    place(p, ui.shot, x, y, w, h, 10, src)
    for j, yy in enumerate([162, 194, 227]):
        mark(
            p,
            x + 35 * w / 521,
            y + (yy - 36) * w / 521,
            39 * w / 521,
            27 * w / 521,
            t - 0.42 - 0.42 * j,
        )
    if vertical:
        text(p, 520, 1132, "Ctrl + 空格、Shift、Ctrl", 44, BLUE, CJK, 0.5, True)
        text(p, 520, 1201, "这三项都不勾", 44, BLUE, CJK, 0.5, True)
    if t < (2.42 if vertical else 3.5):
        sub(p, "微软拼音的「按键」里，", "取消默认的中英文切换键。")
    else:
        sub(p, "只切同一输入法里的中英文。", "纯英文键盘不行，其他语种没试过。")


def hotkey(p, t):
    desk(p)
    title(p, t, "我选了组", "不常用的快捷键")
    a, b = (1.5, 2.29) if vertical else (2.1, 3.49)
    image = ui.default if t < a else ui.recording if t < b else ui.changed
    w = 905 if vertical else 944
    x, y = (66, 583) if vertical else (488, 244)
    h = w * image.height() / image.width()
    sticker(p, image, x + w / 2, y + h / 2, w)
    cx, cy = x + ui.btn.x() * w / 520, y + ui.btn.y() * w / 520
    if t < b:
        k = 1 - ease((t - 0.25) / (a - 0.26))
        pulse(p, cx, cy, t - a, BLUE)
        pointer(p, cx + 25 + 366 * k, cy + 4 + 122 * k, 1)
    else:
        mark(p, x + w / 2, y + h * 0.265, w * 0.52, h * 0.18, t - b, BLUE)
    if t < a + 0.46:
        sub(p, "设置 → 切换热键 → 录制新组合键")
    else:
        sub(p, "Ctrl + Shift + Alt + F12", "和其他软件撞键的机会小些。")
    if vertical:
        text(p, 520, 1285, "默认是 Ctrl + F1，也可以直接用。", 38, INK, CJK, 0.5, True)


def mapping(p, t):
    desk(p, True)
    title(p, t, "然后，", "把 F1 映射过去。", True)
    ty = 638 if vertical else 345
    cx = 520 if vertical else W / 2
    text(p, cx, ty, "PowerToys  /  Keyboard Manager", 48, PALE, LAT, 0.5, True, maxw=898)
    text(p, cx, ty + 82, "键盘管理器  →  重新映射键", 43, ICE, CJK, 0.5, True)
    xx, yy = (cx, ty + 257) if vertical else (300, 629)
    when = [1.69, 3.4] if vertical else [1.79, 3.32]
    k = sum(press(t - a, 0.25) for a in when)
    cap(p, xx, yy, "F1", 200, 125, k, GOLD)
    if vertical:
        line(p, cx, yy + 109, cx, yy + 209, LIME, 6)
        for sign in (-1, 1):
            line(p, cx, yy + 209, cx + 23 * sign, yy + 178, LIME, 6)
        x, y = 75, yy + 347
    else:
        line(p, 485, 639, 625, 639, LIME, 7)
        for sign in (-1, 1):
            line(p, 625, 639, 588, 639 + sign * 31, LIME, 7)
        x, y = 711, yy
    for i, s in enumerate(["Ctrl", "Shift", "Alt", "F12"]):
        w = ([187, 211, 170, 184] if vertical else [218, 241, 182, 216])[i]
        p.save()
        p.setOpacity(ease((t - 0.25 - i * 0.09) / 0.32))
        cap(p, x + w / 2, y, s, w, 118, k, LIME if i == 3 else ICE)
        if i != 3:
            text(p, x + w + 23, y, "+", 38, ICE, MONO, 0.5, True)
        p.restore()
        x += w + 46
    if t < 2.54:
        sub(p, "有时手滑碰到 F1，", "总会蹦出帮助页。")
    elif t < 4.85:
        sub(p, "把 F1 映射到同一组快捷键，", "就能直接切中英文。")
    else:
        sub(p, "要让 PowerToys 在后台运行。", "这样会替代 F1 原来的功能。")


def drag(p, t):
    shot = clip.get(t)
    k = smooth((t - 0.85) / 1.7)
    view = R(613 * k, 43 * k, 978 - 615 * k, 550 - 346 * k)
    place(p, shot, 0, 0, W, H, src=view)
    text(p, 115, 111, "这个圈也能拖。", 68, ICE)
    scribble(p, 118, 181, 408, t - 0.2, GOLD)
    if 1.28 < t < 2.51:
        rx = (777 - view.left()) * W / view.width()
        ry = (135 - view.top()) * H / view.height()
        pulse(p, rx, ry, t - 1.36, size=176)
    if t < 2.47:
        sub(p, "右键勾选「拖动模式」，把圆环放到留白处。")
    else:
        sub(p, "再点一次关掉，位置会记住。")


def colors(p, t):
    desk(p)
    title(p, t, "配色好像", "一不小心做多了……")
    seq = [
        "默认蓝橙",
        "极光",
        "日落",
        "霓虹",
        "墨竹",
        "海盐",
        "琥珀",
        "高对比",
        "樱花粉",
        "暗夜",
        "清新绿",
        "极简灰",
    ]
    for i, name in enumerate(seq):
        row, col = divmod(i, 6)
        x, y = 239 + col * 289, 325 + row * 297
        dt = t - 0.045 * i
        card(p, x, y, "Ctrl+S", dt, name, h=95)
        card(p, x, y + 89, "左键", dt - 0.033, name, True, h=95)
        if dt > 0:
            text(p, x, y + 181, name, 33, INK, CJK, 0.5, True)
        if i == 1:
            mark(p, x, y + 69, 267, 290, t - 2.54, BLUE)
    sub(p, "现在有 12 套。还能自己调颜色。" if t < 2.37 else "比如这套「极光」，配深色背景刚好。")


def closing(p, t):
    desk(p, True)
    title(p, t, "折腾了一圈，", "F1 总算用上了。", True)
    x, y, w, h = (84, 596, 875, 642) if vertical else (239, 283, 1442, 559)
    window(p, x, y, w, h, "随手记.txt")
    line1 = "Ctrl + S"
    line2 = "保存文件"
    text(p, x + 70, y + 194, line1, 70, PALE, MONO, bold=True)
    s = line2[: max(0, int((t - 0.55) * 3.25))]
    a = text(p, x + 70, y + 311, s, 78, ICE, CJK, bold=True)
    if t % 0.95 < 0.52:
        line(p, x + 76 + a, y + 272, x + 76 + a, y + 350, GOLD, 4)
    if t < 2.04:
        card(p, x + w - 223, y + 297, "中文", t - 0.12, "极光", h=117)
    elif t < 3.86:
        card(p, x + w - 238, y + 297, "Ctrl+S", t - 2.18, "极光", h=117)
    text(p, x + 70, y + h - 92, "已保存" if t > 2.35 else "编辑中", 33, PALE, CJK)
    if t > 2.38:
        text(p, x + w - 72, y + h - 92, "随手记.txt", 33, PALE, MONO, 1)
    if t < 2.47:
        sub(p, "代码是我和 AI 一起写的，", "已经开源了。")
    else:
        sub(p, "你们平时拿 F1 干嘛？")


def scenes():
    combo = (0, 1.81, 0.623, (1040, 680, 614, 52))
    if vertical:
        return [
            (0, opener, None),
            (4.8, blender, combo),
            (9.6, start_app, None),
            (14.4, pinyin, None),
            (19.2, hotkey, None),
            (24, mapping, None),
            (31.2, closing, None),
            (36, None, None),
        ]
    return [
        (0, opener, None),
        (4.8, blender, combo),
        (9.6, gameplay, (1, 2.6, 1, (1440, 860, 340, 74))),
        (14.4, wrong_mode, None),
        (19.2, start_app, None),
        (24, pinyin, None),
        (31.2, hotkey, None),
        (38.4, mapping, None),
        (45.6, drag, (2, 17.16, 0.365, (978, 580, 276, 126))),
        (50.4, colors, None),
        (55.2, closing, None),
        (60, None, None),
    ]


def draw_frame(draw, n, at, duration):
    t = (n - round(at * FPS)) / FPS
    im = canvas(W, H, INK)
    p = painter(im)
    try:
        draw(p, t)
        # Use normal cuts between recordings and a short fade only at the end.
        if n / FPS > duration - 0.33:
            p.fillRect(R(0, 0, W, H), rgba("#15171A", smooth((n / FPS - duration + 0.33) / 0.30)))
    finally:
        p.end()
    return im


def render(profile, preview=False):
    global vertical, W, H, clip
    vertical = profile == "portrait"
    W, H = (1080, 1920) if vertical else (1920, 1080)
    cuts = scenes()
    basename = "InputShow-Douyin" if vertical else "InputShow"
    duration = cuts[-1][0]
    proc = None
    if not preview:
        args = [
            FF,
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgra",
            "-s",
            f"{W}x{H}",
            "-r",
            str(FPS),
            "-i",
            "pipe:0",
            "-i",
            str(WORK / (profile + ".wav")),
            "-vf",
            (
                "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1,"
                "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709"
            ),
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-preset",
            "fast",
            "-g",
            "60",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            "-metadata",
            "title=我把 F1 改成了中英切换键",
            str(OUT / (basename + ".mp4")),
        ]
        proc = subprocess.Popen(args, stdin=subprocess.PIPE)
    try:
        for (start, draw, source), (stop, _, _) in pairwise(cuts):
            clip = Clip(*source, stop - start) if source else None
            i0 = round(start * FPS)
            try:
                frames = range(i0, round(stop * FPS))
                if preview:
                    frames = [i0 + 39, round(stop * FPS) - 29]
                for n in frames:
                    im = draw_frame(draw, n, start, duration)
                    if preview:
                        small = im.scaledToWidth(405 if vertical else 720, Qt.SmoothTransformation)
                        small.save(str(WORK / f"{profile}-{draw.__name__}-{n - i0:03}.png"))
                    else:
                        proc.stdin.write(im.constBits().asstring(im.sizeInBytes()))
                    if n == 64 and not preview:
                        im.save(str(OUT / (basename + "-cover.png")))
            finally:
                if clip:
                    clip.close()
    finally:
        if proc:
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("Encoding failed")


if __name__ == "__main__":
    ui = UI()
    try:
        for mode in ("landscape", "portrait"):
            render(mode, "--preview" in sys.argv)
    finally:
        ui.pet.close()
        ui.tmp.cleanup()
