# -*- coding: utf-8 -*-
"""PyInstaller 产物裁剪：移除运行时用不到的 Qt 组件。

清单依据是对 onedir/onefile 产物的实际体积构成测量：
  * opengl32sw / ANGLE / d3dcompiler：只有 OpenGL / QtQuick 渲染会加载，
    本程序全部用 QPainter 光栅绘制，不需要。
  * Qt5Qml / Qt5Quick / Qt5QmlModels / Qt5WebSockets：只被 qwebgl 平台插件
    依赖，Windows 桌面版只用 qwindows。
  * Qt5Svg / Qt5DBus 与 svg 相关插件：程序不读 SVG，也不用 D-Bus。
  * Qt 自带 OpenSSL 1.1：QNetwork 只在 HTTPS 时加载，QLocalSocket 不走 TLS。
  * Qt 翻译文件（*.qm）：程序没有安装 QTranslator，界面文案全部硬编码。
  * 非 qwindows 平台插件、非 qico 图像插件、bearer/generic/xdg 插件：
    Windows 桌面场景不会用到。

新增/删除 Qt 组件时，只需维护本文件；两个 spec 共用。
"""

import os

# 统一用正斜杠比较，避免 Windows 反斜杠转义歧义
_DROP_BINARIES = {
    "PyQt5/Qt5/bin/opengl32sw.dll",
    "PyQt5/Qt5/bin/libEGL.dll",
    "PyQt5/Qt5/bin/libGLESv2.dll",
    "PyQt5/Qt5/bin/d3dcompiler_47.dll",
    "PyQt5/Qt5/bin/Qt5Qml.dll",
    "PyQt5/Qt5/bin/Qt5QmlModels.dll",
    "PyQt5/Qt5/bin/Qt5Quick.dll",
    "PyQt5/Qt5/bin/Qt5WebSockets.dll",
    "PyQt5/Qt5/bin/Qt5Svg.dll",
    "PyQt5/Qt5/bin/Qt5DBus.dll",
    "PyQt5/Qt5/bin/Qt5Network.dll",
    "PyQt5/QtNetwork.pyd",
    "PyQt5/Qt5/bin/libssl-1_1-x64.dll",
    "PyQt5/Qt5/bin/libcrypto-1_1-x64.dll",
}

# 整个目录都不需要的插件
_DROP_PLUGIN_DIRS = (
    "PyQt5/Qt5/plugins/bearer",           # 网络承载插件，QLocalSocket 不用
    "PyQt5/Qt5/plugins/generic",          # 触摸板/输入设备扩展
    "PyQt5/Qt5/plugins/iconengines",      # SVG 图标引擎
    "PyQt5/Qt5/plugins/platformthemes",   # xdg 桌面门户（Linux）
)

_KEEP_PLATFORM = "qwindows.dll"
_KEEP_IMAGEFORMAT = "qico.dll"


def _norm(name):
    return name.replace("\\", "/")


def _drop_binary(name):
    n = _norm(name)
    if n in _DROP_BINARIES:
        return True
    for folder in _DROP_PLUGIN_DIRS:
        if n.startswith(folder + "/"):
            return True
    if n.startswith("PyQt5/Qt5/plugins/platforms/"):
        return os.path.basename(n) != _KEEP_PLATFORM
    if n.startswith("PyQt5/Qt5/plugins/imageformats/"):
        return os.path.basename(n) != _KEEP_IMAGEFORMAT
    return False


def _drop_data(name):
    n = _norm(name)
    return n.startswith("PyQt5/Qt5/translations/") and n.endswith(".qm")


def trim_analysis(binaries, datas):
    """过滤 Analysis 的 binaries/datas，返回新的 TOC 列表。"""
    return (
        [b for b in binaries if not _drop_binary(b[0])],
        [d for d in datas if not _drop_data(d[0])],
    )
