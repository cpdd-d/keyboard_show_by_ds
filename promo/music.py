"""InputShow 两版原创配乐。安装 numpy，运行 python promo/music.py。

也可调用 export('landscape', [1.2, 3.6]) 传入按键时间点，单位为秒。
"""

import wave
from pathlib import Path

import numpy as np

SR = 48_000
BEAT = 60 / 100
TAU = 2 * np.pi
WORK = Path(__file__).resolve().parent / "work"
KEY_TIMES = {
    "landscape": (
        0.57,
        2.66,
        7.29,
        11.32,
        15.21,
        15.4,
        15.56,
        16.8,
        17.32,
        18.41,
        20.15,
        20.31,
        33.31,
        34.69,
        40.19,
        41.72,
        46.11,
        48.02,
        51.31,
        52.5,
        53.7,
        55.83,
        56.20,
        56.53,
        56.76,
        57.2,
        57.55,
    ),
    "portrait": (
        0.57,
        2.66,
        7.29,
        10.55,
        10.71,
        20.71,
        21.49,
        25.69,
        27.4,
        31.83,
        32.2,
        32.53,
        32.76,
        33.2,
        33.55,
    ),
}

# 每个字母一小节，两个版本各自接回 Gm9 → C13 → F6/9 的尾奏。
SCORES = {
    "landscape": "FdgcadBbFAdGgcadgcFAdGgcI",
    "portrait": "FdgcadBbFAdGgcI",
}
# 低音与右手分开写。F 大调，电钢琴中间声部尽量平缓地移动。
CHORDS = {
    "F": (41, [48, 52, 57, 67]),  # Fmaj9
    "d": (38, [48, 53, 57, 64]),  # Dm9
    "g": (31, [50, 53, 58, 69]),  # Gm9
    "c": (36, [52, 58, 62, 69]),  # C13
    "a": (33, [48, 52, 55, 64]),  # Am7
    "B": (34, [50, 53, 57, 60]),  # Bbmaj9
    "b": (34, [49, 53, 55, 60]),  # Bbm6/9
    "A": (33, [49, 52, 55, 58]),  # A7b9
    "G": (31, [47, 53, 57, 64]),  # G13
    "I": (41, [48, 55, 57, 62]),  # F6/9
}

# 右手弹完和弦时偶尔接一两句旋律。每项为起拍、MIDI 音高、时值。
PHRASES = {
    0: [(1.57, 69, 0.7), (2.58, 72, 1.1)],
    1: [(0.62, 69, 0.57), (1.58, 67, 0.46), (2.08, 65, 1.32)],
    3: [(2.58, 67, 0.66), (3.56, 64, 0.35)],
    5: [(1.57, 65, 0.42), (2.09, 69, 1.24)],
    6: [(0.6, 65, 0.44), (1.1, 62, 1.33)],
    7: [(1.55, 61, 1.62)],
    9: [(2.55, 64, 0.47), (3.08, 67, 0.51)],
    10: [(0.09, 69, 1.29), (2.56, 72, 0.55), (3.1, 69, 0.44)],
    12: [(1.59, 65, 0.9), (2.57, 62, 0.46)],
    14: [(1.57, 67, 0.45), (2.08, 72, 1.1)],
    15: [(0.6, 69, 0.87), (2.06, 65, 1.32)],
    17: [(1.6, 64, 0.44), (2.1, 67, 0.94)],
}


def seconds(length):
    return np.arange(round(SR * length)) / SR


def noise(rng, length, low, high):
    """带通噪声，合成鼓刷和键帽的短瞬态。"""
    n = round(SR * length)
    spectrum = np.fft.rfft(rng.normal(size=n))
    f = np.fft.rfftfreq(n, 1 / SR)
    shape = np.exp(-((f / high) ** 4)) * (1 - np.exp(-((f / low) ** 4)))
    x = np.fft.irfft(spectrum * shape, n=n)
    return x / x.std()


def mix_at(track, sec, audio, level, pan=0):
    start = round(sec * SR)
    n = min(len(track) - start, len(audio))
    if n > 0:
        track[start : start + n] += audio[:n, None] * level * np.sqrt([1 - pan, 1 + pan])


def instrument(note, beats, start, bass=False):
    hold = beats * BEAT
    release = 0.085 if bass else 0.17
    t = seconds(hold + release * 6)
    freq = 440 * 2 ** ((note - 69) / 12)
    # 轻微的磁带变速起伏，合奏声部使用相同的时间轴。
    drift = 0.00044 * np.sin(TAU * 0.48 * (t + start)) + 0.00002 * np.sin(TAU * 4.7 * (t + start))
    p = TAU * freq * (t + drift - drift[0])
    if bass:
        x = np.sin(p) + 0.44 * np.sin(2 * p) + 0.22 * np.sin(3 * p) * np.exp(-3 * t)
        x = np.tanh(1.2 * x) * (0.69 * np.exp(-0.9 * t) + 0.31 * np.exp(-5 * t))
        attack = 0.008
    else:
        fm = (0.51 * np.exp(-12 * t) + 0.25 * np.exp(-1.5 * t)) * np.sin(p * 2.002)
        x = np.sin(p + fm) + 0.29 * np.sin(p * 1.003 + 0.45)
        x += 0.15 * np.sin(2 * p) + 0.13 * np.sin(4.97 * p) * np.exp(-18 * t)
        x *= 0.75 * np.exp(-1.62 * t) + 0.25 * np.exp(-0.72 * t)
        x *= 1 + 0.055 * np.sin(TAU * 3.64 * (t + start))
        attack = 0.007
    return x * (1 - np.exp(-t / attack)) * np.exp(-np.maximum(t - hold, 0) / release)


def drums(track, rng, bar, pause):
    t = seconds(0.36)
    kick = np.sin(TAU * (57 * t + 1.37 * (1 - np.exp(-74 * t)))) * np.exp(-20 * t)
    kick += 0.08 * noise(rng, 0.36, 260, 1200) * np.exp(-110 * t)
    kick *= 1 - np.exp(-t / 0.002)
    snare = np.sin(TAU * 194 * t) * np.exp(-51 * t)
    snare += 0.49 * np.sin(TAU * 341 * t) * np.exp(-62 * t)
    snare += 0.64 * noise(rng, 0.36, 600, 4800) * np.exp(-28 * t)
    snare *= 1 - np.exp(-t / 0.003)
    start = 4 * bar * BEAT
    beats = [(0, 0.21)]
    if not pause:
        beats += [(2.56 if bar % 2 else 2.08, 0.17)]
        if bar % 4 == 2:
            beats += [(1.58, 0.11)]
    for beat, level in beats:
        mix_at(track, start + beat * BEAT, kick, level)
    for beat in [1] if pause else [1, 3]:
        mix_at(track, start + beat * BEAT + rng.uniform(0.024, 0.038), snare, 0.064, 0.12)
    for i in range(4 if pause else 8):
        offset = i / 2 + (0.065 if i % 2 else 0)
        brush = noise(rng, 0.36, 4300, 9100) * np.exp(-rng.uniform(29, 53) * t)
        brush *= 1 - np.exp(-t / 0.004)
        level = (0.019 if i % 2 else 0.012) * rng.uniform(0.74, 1.12)
        mix_at(track, start + offset * BEAT + rng.uniform(0.01, 0.023), brush, level, -0.31)


def render(version):
    """合成不含按键音效的背景音乐，返回 48kHz 立体声数组。"""
    score = SCORES[version]
    rng = np.random.default_rng(242)
    n = round(SR * len(score) * 4 * BEAT)
    keys = np.zeros((n, 2), np.float32)
    backing = np.zeros_like(keys)
    for bar, chord in enumerate(score):
        start = bar * 4 * BEAT
        root, notes = CHORDS[chord]
        quiet = bar in (0, 7, len(score) - 1)
        pause = bar in (6, len(score) - 2)
        # 左右手略微错开。每组起拍不完全对齐，保留松弛感。
        attacks = [(0, 3.68, 1)]
        if not quiet and not pause and bar % 4 != 1:
            after = (2.56, 1.55, 2.05, 2.56)[bar % 4]
            attacks = [(0, after - 0.35, 1), (after, 3.75 - after, 0.57)]
        for beat, duration, vel in attacks:
            for i, note in enumerate(notes):
                at = start + beat * BEAT + i * 0.009 + rng.uniform(0.006, 0.017)
                level = 0.054 * vel * rng.uniform(0.9, 1.07)
                mix_at(
                    keys, at, instrument(note, duration, at), level, [-0.33, 0.14, -0.12, 0.41][i]
                )
        phrase = PHRASES.get(bar, [])
        if bar >= len(score) - 7:
            phrase = PHRASES.get(bar - len(score) + 15, [])
        if chord == "I":
            phrase = [(0.14, 65, 3.26)]
        for beat, note, length in phrase:
            at = start + beat * BEAT + rng.uniform(0.004, 0.021)
            mix_at(keys, at, instrument(note, length, at), 0.072, 0.15)
        bass = [(0, root, 3.29)]
        if not quiet and not pause and bar % 3:
            bass = [(0, root, 1.86), (2.55, root + (12 if bar % 2 else 7), 0.72)]
        for beat, note, length in bass:
            at = start + beat * BEAT + 0.016
            mix_at(backing, at, instrument(note, length, at), 0.128 if note == root else 0.084)
        if not quiet:
            drums(backing, rng, bar, pause)

    # 电钢琴只加少量短室内混响。
    fft_size = 1 << (n + SR - 1).bit_length()
    t = seconds(1)
    for channel in range(2):
        room = noise(rng, 1, 310, 4100) * np.exp(-7 * t) * (t > 0.013)
        room *= 0.21 / np.linalg.norm(room)
        tail = np.fft.irfft(np.fft.rfft(room, fft_size) * np.fft.rfft(keys[:, channel], fft_size))
        keys[:, channel] += tail[:n]
    track = np.tanh(1.17 * (backing + keys))
    track[-SR:] *= np.cos(np.pi * t[:, None] / 2) ** 2
    track *= 10 ** (-22.5 / 20) / np.sqrt(np.mean(track**2))
    return track


def add_keys(track, key_times):
    """以秒为单位，将按下与弹起的声音叠加到背景上。"""
    rng = np.random.default_rng(443)
    t = seconds(0.12)
    duck = np.ones(len(track))
    clicks = np.zeros_like(track)
    for sec in sorted(key_times):
        if not 0 <= sec < len(track) / SR:
            raise ValueError(f"按键时间超出片长 {sec}")
        start = max(0, round((sec - 0.04) * SR))
        end = min(len(track), round((sec + 0.22) * SR))
        dt = np.arange(start, end) / SR - sec
        env = np.exp(-((dt / np.where(dt < 0, 0.02, 0.095)) ** 2))
        duck[start:end] = np.minimum(duck[start:end], 1 - 0.21 * env)
        pan = rng.uniform(-0.22, 0.22)
        for delay, level in [(0, 0.34), (rng.uniform(0.07, 0.121), 0.185)]:
            f = rng.uniform(300, 416) * (1.35 if delay else 1)
            click = 0.31 * np.sin(TAU * f * t) * np.exp(-88 * t)
            click += 0.22 * np.sin(TAU * f * 2.55 * t) * np.exp(-112 * t)
            click += 0.19 * np.sin(TAU * 4.63 * f * t) * np.exp(-202 * t)
            click += 0.45 * noise(rng, 0.12, 520, 1800) * np.exp(-132 * t)
            click += 0.61 * noise(rng, 0.12, 3100, 7500) * np.exp(-350 * t)
            click *= 1 - np.exp(-t / 0.00035)
            click += 0.17 * noise(rng, 0.12, 1500, 6100) * np.exp(-(((t - 0.007) / 0.0016) ** 2))
            mix_at(clicks, sec + delay, click / np.max(np.abs(click)), level, pan)
    mix = clicks + track * duck[:, None]
    return mix / max(1, np.max(np.abs(mix)) / 0.86)


def export(version, key_times=None):
    track = add_keys(render(version), KEY_TIMES[version] if key_times is None else key_times)
    path = WORK / f"{version}.wav"
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as dest:
        dest.setparams((2, 2, SR, len(track), "NONE", ""))
        dest.writeframes(np.rint(track * 32767).astype("<i2").tobytes())
    print(f"{path}  {len(track) / SR:g}s  {20 * np.log10(np.max(np.abs(track))):.1f} dBFS peak")
    return path


if __name__ == "__main__":
    for version in SCORES:
        export(version)
