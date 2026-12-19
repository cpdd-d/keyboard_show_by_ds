# <img src="ips.png" width="40" alt=""> InputShow · 键鼠显示与中英切换

InputShow 是基于“蓝色大肥鱼”的 Windows 桌面工具。录屏讲解时，观众能看到你按下的组合键、鼠标点击和滚轮方向。即使任务栏已隐藏，使用本软件的热键切换中英模式后，屏幕上也会短暂显示「中文」或「英文」。

[English](#english) · [MIT 开源许可](LICENSE.txt) · [宣传片制作说明](promo/README.md)

## 🚀 快速上手

1. 双击单文件版 `inputshow.exe` 即可运行，无需另装 Python。使用目录版时，先解压整个文件夹，再运行 `inputshow_portable.exe`，保留旁边的 `_internal` 目录。
2. 打开记事本，按 `Ctrl+A` 或滚动鼠标，观察屏幕上的卡片。右键圆环或托盘图标，在「设置」里分别控制键盘和鼠标显示。
3. 在右键菜单勾选「拖动模式」，按住圆环拖到合适的位置，松开后关闭拖动模式。位置会自动保存。
4. 右键托盘图标，选择「显示 / 隐藏」。再次启动程序也能唤起已有窗口。

新版已精简设置菜单。原来的「调整位置」改用「拖动模式」，测试中英切换时直接在输入框按热键即可。

> **录屏提醒**　按键卡片可能暴露密码、验证码等敏感输入。输入前请隐藏面板或退出程序。

## ⌨️ 切换中英输入模式

此功能只切换**同一个中文输入法内的中文和英文模式**。请先选中微软拼音等带有这两种模式的输入法。它不会切换 Windows 键盘布局。纯英文键盘无法切到中文，其他语种尚未测试。只用按键显示功能时，可以跳过以下设置。

1. 在 Windows 设置中打开「时间和语言 → 语言和区域」，进入中文的语言选项，找到「微软拼音 → 键盘选项 → 按键」。在「中/英文模式切换」下，取消已勾选的 `Ctrl + 空格键`、`Shift` 或 `Ctrl`，避免原来的切换键干扰演示。
2. 右键圆环或托盘图标，打开「设置 → 切换热键」，确认已启用。默认是 `Ctrl+F1`。需要换键时，选择「录制新组合键」，按下修饰键和主键，按 `Esc` 可取消录制。
3. 关闭设置窗口，点击目标应用的文本框，按热键并试打几个字。切换提示只在使用本软件热键时出现。若提示「请先选择中文输入法」，请检查当前键盘布局。若提示「中英切换失败」，请确认输入框已有焦点，部分窗口可能不支持切换。

### 可选操作 · 用 F1 一键切换

在 InputShow 里录制一个较少使用的组合，例如 `Ctrl+Shift+Alt+F12`。在 [PowerToys Keyboard Manager](https://learn.microsoft.com/zh-cn/windows/powertoys/keyboard-manager) 中添加按键映射，将 `F1` 对应到**同一组合**，保存并让 PowerToys 在后台运行，保持 Keyboard Manager 启用。

映射生效时，按 `F1` 会发送这个组合，替代原有的帮助或打开网页功能。较少使用的组合能降低快捷键冲突的概率。若应用已占用该组合，请同步修改两处设置。要恢复 `F1`，请关闭这条映射。

## ✨ 显示与个性化

- **按键与鼠标**　支持字母、数字、符号、F1–F24、方向键、左右修饰键、媒体键、鼠标左中右键与滚轮。`Ctrl+Shift+S` 会合并成一张卡片。单键按住至少 0.6 秒，松开后可看到 `A*2s` 这样的时长提示。
- **主题色**　12 套预设包含极光、霓虹、海盐、日落、墨竹、琥珀和高对比。菜单中上方色样代表键盘，下方代表鼠标。「自定义颜色…」可分别预览文字与背景，保存后随时能切回「我的配色」。
- **字体与尺寸**　默认使用系统的 Microsoft YaHei。通过「设置 → 字体 → 浏览字体文件…」加载 `.ttf`、`.otf` 或 `.ttc`，程序会记住路径。字号、面板大小、卡片尺寸与显示时长均可调整。
- **按需刷新**　卡片滑入和淡出时按所选刷新率绘制，静止时暂停逐帧刷新。隐藏面板后，动画和置顶检查也会暂停。
- **单实例与设置**　重复启动唤起原窗口。程序通过 QSettings 保存偏好，可选开机自启动。

![按键与鼠标显示示例](docs/screenshot.jpg)

## 🛠️ 从源码运行与打包

在 Windows 项目目录中运行以下命令。示例使用 Python 3.13。PyQt5 负责绘制、托盘和设置界面，pynput 监听键盘和鼠标。

```powershell
py -3.13 -m pip install -r requirements.txt
py -3.13 main.py
```

打包时额外安装 PyInstaller，然后从三种构建命令中选一种。

```powershell
py -3.13 -m pip install "pyinstaller>=6.0"
.\db.bat            # 默认目录版
.\db.bat onefile    # 单文件版
.\db.bat both       # 同时构建两个版本
```

| | 目录版（默认） | 单文件版 |
| --- | --- | --- |
| 输出 | `dist\inputshow_portable\inputshow_portable.exe` | `dist\inputshow.exe` |
| 启动 | 从目录直接运行，通常较快 | 每次启动先解压至临时目录 |
| 分发 | 压缩整个目录，包含 `_internal` | 分发一个 exe |

脚本使用 `ips.ico` 和 `ips.png` 作为图标，排除 QtWebEngine、numpy 等模块，并通过 `build_trim.py` 裁剪未使用的 OpenGL/ANGLE、QtQuick/Qml、翻译文件和 QtNetwork 等组件。可将 UPX 放在 `C:\upx`，设置环境变量 `UPX_NO=1` 可关闭压缩。

## ❓ 常见问题

**按键卡片没有出现？** 请检查托盘菜单中的「显示 / 隐藏」以及「设置 → 键盘按键显示」。卡片显示物理按键，无法显示输入法候选词。UAC 安全桌面、Ctrl+Alt+Del 界面和部分独占全屏应用可能遮挡面板。

**启动时报 “Could not create temporary directory!”？** 单文件版需要在临时目录解压。请检查 `%TEMP%` 的写入权限、磁盘空间和安全软件拦截记录，也可直接使用目录版。

---

<a id="english"></a>

# <img src="ips.png" width="40" alt=""> InputShow · Keyboard + Mouse Input Overlay

InputShow is a Windows desktop utility based on “Big Blue Fat Fish”. During a tutorial, viewers can follow keyboard shortcuts, mouse clicks and scrolling. With the taskbar hidden, a brief card still shows the result of a Chinese or English mode switch triggered by InputShow. The project is available under the [MIT license](LICENSE.txt).

## 🚀 Getting started

1. Run `inputshow.exe` directly. The packaged app includes Python. For the portable build, extract the entire folder and run `inputshow_portable.exe` with `_internal` beside it.
2. Try a shortcut or the mouse wheel in Notepad. Right-click the ring or tray icon and open **设置** (Settings) to toggle keyboard and mouse cards separately.
3. Enable **拖动模式** (Drag mode) in the main menu, drag the ring, then disable drag mode. The app saves the new position.
4. Choose **显示 / 隐藏** (Show / Hide) from the tray menu to hide or restore the overlay. Launching InputShow again brings back the existing window.

The streamlined menu uses drag mode for positioning. Test the input-mode shortcut directly in a text field.

> Hide the overlay or quit before typing passwords, verification codes or other sensitive information. Viewers may see the keystrokes.

## ⌨️ Chinese and English input modes

The hotkey switches modes **within a Chinese input method** such as Microsoft Pinyin. It leaves the Windows keyboard layout unchanged. An English-only layout cannot switch to Chinese. Other languages are untested. Skip these steps if you only need the overlay.

1. Open **Time & language → Language & region** in Windows Settings. Under the Chinese language options, open **Microsoft Pinyin → Keyboard options → Keys**. Clear the existing Chinese/English mode shortcuts such as `Ctrl+Space`, `Shift` or `Ctrl` to prevent accidental switches.
2. In InputShow, open **设置 → 切换热键** and enable the hotkey. The default is `Ctrl+F1`. Select **录制新组合键** to record a new combination, or press `Esc` to cancel.
3. Close the dialog, focus a text field and try the shortcut. InputShow briefly shows **中文** (Chinese) or **英文** (English) after its own hotkey runs. If the switch fails, check the active layout and text field. Some windows do not support this operation.

### Optional F1 shortcut

Record an uncommon combination such as `Ctrl+Shift+Alt+F12` in InputShow. In [PowerToys Keyboard Manager](https://learn.microsoft.com/en-us/windows/powertoys/keyboard-manager), map `F1` to **the same combination** and save. Keep PowerToys running with Keyboard Manager enabled.

The mapping replaces the usual F1 help action while active. An uncommon combination reduces the risk of shortcut conflicts. If another app uses it, change the shortcut in both places. Disable the mapping to restore F1.

## ✨ Features

- **Input cards** show keyboard and media keys, the three main mouse buttons and the scroll wheel. Shortcuts like `Ctrl+Shift+S` share a single card. Hold a single key for at least 0.6 seconds to see its duration on release.
- **Twelve themes** include a high-contrast option. The top swatch shows keyboard colors and the bottom swatch shows mouse colors. Preview custom text and background colors under **主题色 → 自定义颜色…** and recall your saved palette with **我的配色**.
- **Custom fonts** can replace the default Microsoft YaHei. Choose **字体 → 浏览字体文件…** for `.ttf`, `.otf` or `.ttc` files. Adjust the font, overlay and card sizes independently.
- **On-demand rendering** animates cards at your selected refresh rate and pauses frame updates when the cards settle. Hiding the overlay also pauses topmost checks. QSettings stores your preferences, including optional startup at sign-in.

## 🛠️ Run from source and build

From the project folder on Windows, install PyQt5 and pynput, then start the app. These examples use Python 3.13.

```powershell
py -3.13 -m pip install -r requirements.txt
py -3.13 main.py
```

To package the app, install PyInstaller and choose one build command.

```powershell
py -3.13 -m pip install "pyinstaller>=6.0"
.\db.bat            # Portable folder (default)
.\db.bat onefile    # Single executable
.\db.bat both       # Build both
```

| | Portable (default) | Single file |
| --- | --- | --- |
| Output | `dist\inputshow_portable\inputshow_portable.exe` | `dist\inputshow.exe` |
| Startup | Runs directly from the folder | Extracts to a temporary folder on each launch |
| Sharing | Zip the whole folder, including `_internal` | Share one executable |

Both builds use `build_trim.py` to remove unused Qt components such as OpenGL/ANGLE, QtQuick/Qml, translations and QtNetwork. Place UPX in `C:\upx` for optional compression. Set `UPX_NO=1` to disable it.

## ❓ FAQ

**Missing keystrokes?** Check the tray visibility toggle and **设置 → 键盘按键显示**. Cards show physical keys. Input method candidates are unavailable. The overlay may be obscured on the UAC secure desktop, the Ctrl+Alt+Del screen or in exclusive full-screen apps.

**“Could not create temporary directory!”** The single-file build needs to extract at startup. Check `%TEMP%` permissions, free space and security software alerts, or use the portable build.
