# 我把 F1 改成了中英切换键

这两支视频从实际使用场景讲起，演示教学录屏里的按键提示、微软拼音的中英文模式，以及可选的 [PowerToys 键盘映射](https://learn.microsoft.com/zh-cn/windows/powertoys/keyboard-manager)。结尾回到记事本，用 Ctrl + S 保存笔记。

| 版本 | 画面 | 时长 | 输出 |
| --- | --- | --- | --- |
| B 站横版 | 1920 × 1080 | 60 秒 | `InputShow.mp4` |
| 抖音竖版 | 1080 × 1920 | 36 秒 | `InputShow-Douyin.mp4` |

两个版本都采用 30 fps、H.264 视频和 AAC 立体声。字幕直接放在画面里，没有旁白。竖版重新安排了标题、操作区域和字幕，只保留了按键显示和切换设置的主要步骤。横版还演示了长按计时、鼠标操作、位置拖动和 12 套配色。

## 准备本地素材

将素材放入 `promo/work/inputs/`，也可以通过环境变量 `INPUTSHOW_MEDIA` 指定目录。项目不附带个人录屏和截图。

| 文件 | 用途 |
| --- | --- |
| `blender.mp4` | Blender 中显示 Shift+A |
| `keys.mp4` | 长按 W、滚轮和鼠标点击 |
| `drag.mp4` | 拖动圆环、取消拖动模式 |
| `pinyin.png` | 微软拼音「按键」页中「中/英文模式切换」区域 |

原片的录屏尺寸为 1920 × 1080，微软拼音截图为 700 × 252。换素材时，在 `render.py` 的 `scenes()` 中调整起点、速度和裁剪范围，并检查各段特写使用的坐标。记事本与键盘映射是操作示意。卡片、设置菜单和热键窗口由当前程序使用临时配置绘制，不启用全局输入监听，不修改系统设置。

## 本地生成

在 Windows 项目根目录运行下列命令。示例使用 Python 3.13，字体为 Noto Sans SC、Microsoft YaHei UI、Segoe UI 和 Consolas。视频制作的额外依赖无需打包进应用。

```powershell
py -3.13 -m pip install -r requirements.txt numpy imageio-ffmpeg
py -3.13 promo/music.py
py -3.13 promo/render.py --preview
py -3.13 promo/render.py
```

`music.py` 本地合成两段配乐和按键音。修改节奏时，可在 `KEY_TIMES` 里重新指定按键时点。配乐和预览图位于 `promo/work/`。最后一步会在 `dist/InputShow/` 生成或覆盖两支 MP4 和对应的 PNG 封面。
