"""跨进程读写 Windows 输入法的中/英状态。

踩过的坑（都是实测结论）：
  * ImmGetContext / ImmSetConversionStatus 拿到的 HIMC 是进程内句柄，对别的进程的
    窗口只会返回 NULL；TSF 的 ITfThreadMgr 隔间也是"每线程"的，外部进程接管不了。
    可行路径是给目标窗口的"默认 IME 窗口"(ImmGetDefaultIMEWnd) 发 WM_IME_CONTROL。
  * Win11 的微软拼音(ChsIME) 是 TSF 输入法：IMC_SETCONVERSIONMODE 只改掉 IMM32
    兼容层里的缓存值，回读是目标值、输入法实际状态没变，一两百毫秒后缓存又被 IME
    同步回去 —— 这就是"切换时闪一下、但没有切换成功"的原因。
    真正生效的是开关状态：
        切英文：IMC_SETOPENSTATUS = 0
        切中文：IMC_SETOPENSTATUS = 1，再 IMC_SETCONVERSIONMODE | IME_CMODE_NATIVE
  * 顶层窗口的 IME 上下文常常不是真正在用的那个。WinUI 应用（新版记事本）的文本框
    挂在子窗口上，子窗口的 IME 窗口才是真的；Chrome/Electron 里还存在第二个"诱饵"
    上下文，写它返回成功但立刻弹回。
  * 所以只写"焦点窗口"对应的那一个 IME 窗口（_candidate_hwnds 已按焦点优先排序），
    写完复读验证；不再向所有上下文广播 —— 广播会让输入法指示器来回闪。
  * Chromium/Electron 还有一层：没有输入框焦点时，写入只停在兼容层，等输入框重新
    获得焦点，它又会用自己缓存的状态覆盖回去。所以成功切换后还要在短时间内盯住
    上下文，一旦被弹回就补写一次（_watch_and_reapply）。
"""

import ctypes
import threading
import time
from ctypes import wintypes

WM_IME_CONTROL = 0x0283
IMC_GETCONVERSIONMODE = 0x0001
IMC_SETCONVERSIONMODE = 0x0002
IMC_GETOPENSTATUS = 0x0005
IMC_SETOPENSTATUS = 0x0006

IME_CMODE_NATIVE = 0x0001
LANG_CHINESE = 0x04
SMTO_BLOCK = 0x0001
SMTO_ABORTIFHUNG = 0x0002
TIMEOUT_MS = 200
MAX_CHILDREN = 160
# 写完到复读之间的等待：微软拼音处理 WM_IME_CONTROL 后要让消息循环跑一轮
SETTLE_SECONDS = 0.08
# 切换后盯住上下文的时间。Chromium/Electron 在没有输入框焦点时，写入只会落到
# 兼容层；等输入框重新获得焦点，它又会用自己缓存的状态覆盖回去。这段时间内
# 一旦发现状态被弹回，就补写一次，让"先按热键、再点输入框"也能真正生效。
GUARD_SECONDS = 2.5
GUARD_INTERVAL = 0.08

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_imm32 = ctypes.WinDLL("imm32", use_last_error=True)

_user32.GetForegroundWindow.restype = wintypes.HWND
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_user32.GetWindowThreadProcessId.restype = wintypes.DWORD
_user32.GetKeyboardLayout.argtypes = [wintypes.DWORD]
_user32.GetKeyboardLayout.restype = wintypes.HKL
_user32.IsWindow.argtypes = [wintypes.HWND]
_user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user32.SendMessageTimeoutW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                        wintypes.LPARAM, wintypes.UINT, wintypes.UINT,
                                        ctypes.POINTER(ctypes.c_size_t)]
_user32.SendMessageTimeoutW.restype = ctypes.c_size_t
_user32.EnumChildWindows.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.LPARAM]

_imm32.ImmIsIME.argtypes = [wintypes.HKL]
_imm32.ImmIsIME.restype = wintypes.BOOL
_imm32.ImmGetDefaultIMEWnd.argtypes = [wintypes.HWND]
_imm32.ImmGetDefaultIMEWnd.restype = wintypes.HWND

# 最近一次切换的诊断信息，给上层写日志用
last_info = {}


class _GUITHREADINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("hwndActive", wintypes.HWND), ("hwndFocus", wintypes.HWND),
                ("hwndCapture", wintypes.HWND), ("hwndMenuOwner", wintypes.HWND),
                ("hwndMoveSize", wintypes.HWND), ("hwndCaret", wintypes.HWND),
                ("rcCaret", wintypes.RECT)]


def _class_of(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    try:
        _user32.GetClassNameW(hwnd, buf, 256)
    except Exception:
        return ""
    return buf.value


def _send(ime_wnd, command, value=0):
    result = ctypes.c_size_t(0)
    ok = _user32.SendMessageTimeoutW(ime_wnd, WM_IME_CONTROL, command, value,
                                     SMTO_BLOCK | SMTO_ABORTIFHUNG, TIMEOUT_MS,
                                     ctypes.byref(result))
    return bool(ok), result.value


def _children(hwnd):
    out = []
    CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _cb(child, _param):
        out.append(child)
        return len(out) < MAX_CHILDREN

    try:
        _user32.EnumChildWindows(hwnd, CB(_cb), 0)
    except Exception:
        pass
    return out


def _candidate_hwnds(hwnd):
    """能承载输入焦点的窗口：焦点子窗口 -> 光标窗口 -> 顶层 -> 子孙。"""
    order = []
    pid = wintypes.DWORD(0)
    tid = _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if tid:
        info = _GUITHREADINFO()
        info.cbSize = ctypes.sizeof(_GUITHREADINFO)
        try:
            if _user32.GetGUIThreadInfo(tid, ctypes.byref(info)):
                for h in (info.hwndFocus, info.hwndCaret):
                    if h and h not in order:
                        order.append(h)
        except Exception:
            pass
    if hwnd not in order:
        order.append(hwnd)
    yield from order
    # 常见情形下焦点窗口已能应答，无需枚举整棵窗口树。
    for child in _children(hwnd):
        if child not in order:
            yield child


def _keyboard_layout(hwnd):
    tid = _user32.GetWindowThreadProcessId(hwnd, None) if hwnd else 0
    return _user32.GetKeyboardLayout(tid) if tid else None


def _iter_contexts(hwnd=None):
    if hwnd is None:
        hwnd = _user32.GetForegroundWindow()
    if not hwnd:
        return
    pid = wintypes.DWORD(0)
    tid = _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not tid or not _imm32.ImmIsIME(_user32.GetKeyboardLayout(tid)):
        return

    seen = set()
    for index, cand in enumerate(_candidate_hwnds(hwnd)):
        if not _user32.IsWindow(cand):
            continue
        ime_wnd = _imm32.ImmGetDefaultIMEWnd(cand)
        if not ime_wnd or ime_wnd in seen or not _user32.IsWindow(ime_wnd):
            continue
        seen.add(ime_wnd)
        ok_open, open_status = _send(ime_wnd, IMC_GETOPENSTATUS)
        ok_mode, mode = _send(ime_wnd, IMC_GETCONVERSIONMODE)
        if not (ok_open and ok_mode):
            continue
        yield {
            "index": index,
            "hwnd": cand,
            "cls": _class_of(cand),
            "ime_wnd": ime_wnd,
            "pid": pid.value,
            "open": bool(open_status),
            "mode": mode,
            # 注意：能不能算"中文"必须同时看开关状态。微软拼音切英文后
            # open=0，但 mode 里的 NATIVE 位可能还是旧值。
            "chinese": bool(open_status) and bool(mode & IME_CMODE_NATIVE),
        }


def contexts(hwnd=None):
    """完整枚举仅供诊断。"""
    return list(_iter_contexts(hwnd))


def read_state(hwnd=None):
    return next(_iter_contexts(hwnd), None)


def _is_chinese(ctx):
    return bool(ctx["open"]) and bool(ctx["mode"] & IME_CMODE_NATIVE)


def _write(ime_wnd, mode, chinese):
    """写入目标状态。

    顺序很重要（实测）：切中文必须先把输入法打开、再补 NATIVE 位；
    只写 conversion mode 会被微软拼音忽略并弹回。
    """
    if chinese:
        _send(ime_wnd, IMC_SETOPENSTATUS, 1)
        ok, _ = _send(ime_wnd, IMC_SETCONVERSIONMODE,
                      int(mode) | IME_CMODE_NATIVE)
    else:
        _send(ime_wnd, IMC_SETCONVERSIONMODE,
              int(mode) & ~IME_CMODE_NATIVE)
        ok, _ = _send(ime_wnd, IMC_SETOPENSTATUS, 0)
    return bool(ok)


def _query(ime_wnd):
    ok_open, opened = _send(ime_wnd, IMC_GETOPENSTATUS)
    ok_mode, mode = _send(ime_wnd, IMC_GETCONVERSIONMODE)
    if not (ok_open and ok_mode):
        return None
    return {"open": bool(opened), "mode": int(mode)}


_guard_lock = threading.Lock()
_guard_token = 0


def _watch_and_reapply(hwnd, ime_wnd, want_zh, layout, token):
    """切换后盯住上下文一小段时间，状态被目标窗口弹回时补写一次。

    Chromium/Electron 在没有输入框焦点时收不到真实的 IME 状态变更：写入只会
    停在兼容层，输入框重新获得焦点时又会用自己缓存的状态覆盖回去。这里在
    短暂窗口内发现"状态被弹回"就补写，覆盖住那次回滚，使"先在空白处按热键、
    再点进输入框"也能真正生效。
    """
    def run():
        deadline = time.monotonic() + GUARD_SECONDS
        while time.monotonic() < deadline:
            time.sleep(GUARD_INTERVAL)
            with _guard_lock:
                if token != _guard_token:
                    return          # 用户又切了一次，旧任务作废
            if _user32.GetForegroundWindow() != hwnd or _keyboard_layout(hwnd) != layout:
                return
            st = _query(ime_wnd)
            if st is None:
                return
            if _is_chinese(st) != want_zh:
                with _guard_lock:
                    if (token == _guard_token and _user32.GetForegroundWindow() == hwnd
                            and _keyboard_layout(hwnd) == layout):
                        _write(ime_wnd, st["mode"], want_zh)
                return

    threading.Thread(target=run, daemon=True).start()


def toggle():
    """切换中/英。返回 'zh' / 'en' / None。

    只写焦点窗口的 IME 上下文，写完复读验证；失败再试一次（最多两轮）。
    不做"全量广播 + 多轮等待"，那会让输入法指示器来回闪、还拖慢调用方。
    """
    # 在读写前就取消上一轮补写，避免快速连切时旧线程撤销新的切换。
    global _guard_token
    with _guard_lock:
        _guard_token += 1
        token = _guard_token
    last_info.clear()
    hwnd = _user32.GetForegroundWindow()
    layout = _keyboard_layout(hwnd)
    # HKL 低字的低 10 位是主语言。英文键盘有时也会应答兼容层消息。
    if layout and ((layout & 0x3FF) != LANG_CHINESE or not _imm32.ImmIsIME(layout)):
        last_info.update({"result": None, "reason": "unsupported-layout"})
        return None
    cur = read_state(hwnd) if layout else None
    if not cur:
        last_info.update({"result": None, "reason": "no-context"})
        return None

    want_zh = not _is_chinese(cur)
    last_info.update({
        "want": "zh" if want_zh else "en",
        "current": "zh" if _is_chinese(cur) else "en",
        "source": cur["cls"],
        "attempts": 0,
    })

    ime_wnd = cur["ime_wnd"]
    for attempt in (1, 2):
        last_info["attempts"] = attempt
        now = cur if attempt == 1 else _query(ime_wnd)
        if now is None:
            last_info.update({"result": None, "reason": "no-ime-window"})
            return None
        if _user32.GetForegroundWindow() != hwnd or _keyboard_layout(hwnd) != layout:
            last_info.update({"result": None, "reason": "input-changed"})
            return None
        _write(ime_wnd, now["mode"], want_zh)
        time.sleep(SETTLE_SECONDS)

        after = _query(ime_wnd)
        if after is None:
            continue
        if _user32.GetForegroundWindow() != hwnd or _keyboard_layout(hwnd) != layout:
            last_info.update({"result": None, "reason": "input-changed"})
            return None
        state_zh = _is_chinese(after)
        last_info["after"] = "open=%s mode=0x%04X" % (
            after["open"], after["mode"])
        if state_zh == want_zh:
            last_info.update({"result": "zh" if want_zh else "en",
                              "winner": cur["cls"]})
            _watch_and_reapply(hwnd, ime_wnd, want_zh, layout, token)
            return last_info["result"]

    last_info.update({"result": None, "reason": "reverted"})
    return None


def debug_report(hwnd=None):
    if hwnd is None:
        hwnd = _user32.GetForegroundWindow()
    lines = ["foreground hwnd=0x%X class=%s" % (hwnd or 0, _class_of(hwnd) if hwnd else "-")]
    for c in contexts(hwnd):
        lines.append("  [%2d] %-34s open=%-5s mode=0x%04X chinese=%-5s ime=0x%X"
                     % (c["index"], c["cls"][:34], c["open"], c["mode"],
                        c["chinese"], c["ime_wnd"]))
    return "\n".join(lines)


if __name__ == "__main__":
    print(debug_report())
    for i in range(2):
        got = toggle()
        time.sleep(0.4)
        print("toggle %d ->" % (i + 1), got, last_info)
        print(debug_report())
