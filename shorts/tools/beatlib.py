"""공용: 직접 합성 BGM(128BPM, F-G-Em-Am), 글자 도구, 렌더/인코딩."""
import math, subprocess
import numpy as np
from scipy.signal import lfilter
from scipy.io import wavfile
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SR = 1080, 1920, 30, 44100
BLACK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
JP, KR = 0, 1
BG = (14, 14, 16); WHITE = (245, 245, 245); GRAY = (150, 150, 155)
DIM = (70, 70, 76); ACC = (255, 214, 64)
BPM = 128; QB = 60 / BPM; BAR = 4 * QB
def bt(bar, beat=0.0): return (bar + beat / 4) * BAR

_fc = {}
def F(p, s, i=KR):
    k = (p, s, i)
    if k not in _fc: _fc[k] = ImageFont.truetype(p, s, index=i)
    return _fc[k]
def ease(t): t = max(0., min(1., t)); return 1 - (1 - t) ** 3
def pop_at(t, t0, d=0.12): return ease((t - t0) / d)
def mixc(c, a, bg): return tuple(int(bg[i] + (c[i] - bg[i]) * a) for i in range(3))
def fit(t, s, p=BLACK, maxw=960, idx=KR):
    while F(p, s, idx).getlength(t) > maxw and s > 20: s -= 4
    return F(p, s, idx)
def ctext(d, y, s, f, c, a=1.0, cx=W / 2, bg=BG, lift=0):
    if a <= 0: return
    d.text((cx - f.getlength(s) / 2, y + (1 - a) * lift), s, font=f, fill=mixc(c, a, bg))

def beat_bar(d, t, bg=BG, y=110):
    k = int(t / QB) % 4; ph = (t % QB) / QB
    for i in range(4):
        x = W / 2 - 90 + i * 60
        col = mixc(ACC, 1 - 0.6 * ph, bg) if i == k else mixc((60, 60, 66), 1, bg)
        d.rounded_rectangle((x - 18, y, x + 18, y + 10), radius=5, fill=col)

# ---------------- 음악 ----------------
rng = np.random.default_rng(7)
def tt(d): return np.arange(int(d * SR)) / SR
def kick():
    x = tt(0.35); f = 45 + 90 * np.exp(-x * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * 9) * 0.9
def clap():
    x = tt(0.18); n = lfilter([1, -1], [1, -0.6], rng.standard_normal(len(x)))
    return n * np.exp(-x * 25) * 0.22
def hat():
    x = tt(0.05); n = np.diff(rng.standard_normal(len(x) + 1))
    return n * np.exp(-x * 90) * 0.08
def saw(f, d, det=0.0):
    x = tt(d); return 2 * ((x * f * (1 + det)) % 1) - 1
def lp(sig, a): return lfilter([1 - a], [1, -a], sig)
def note(m): return 440 * 2 ** ((m - 69) / 12)
CH = [(65, [65, 69, 72]), (67, [67, 71, 74]), (64, [64, 67, 71]), (69, [69, 72, 76])]

class Mix:
    def __init__(self, nbars):
        self.nbars = nbars; self.total = nbars * BAR
        self.N = int(self.total * SR) + SR
        self.mus = np.zeros(self.N); self.vox = np.zeros(self.N)
    def put(self, buf, t0, sig):
        s0 = int(t0 * SR); e = min(self.N, s0 + len(sig)); buf[s0:e] += sig[:e - s0]
    def music(self, full_from=1, drops=(), silent=()):
        """drops: {(bar, from_beat)} 해당 마디의 from_beat 이후 음악 끊김"""
        dd = dict(drops)
        for bar in range(self.nbars):
            if bar in silent: continue
            root, tri = CH[bar % 4]; full = bar >= full_from
            for b in range(4):
                if bar in dd and b >= dd[bar]: continue
                tb = bt(bar, b)
                self.put(self.mus, tb, kick())
                if full and b in (1, 3): self.put(self.mus, tb, clap())
                self.put(self.mus, tb + QB / 2, hat())
                if full:
                    for e in range(2):
                        bn = note(root - 24 + (12 if e else 0)); dur = QB / 2 * 0.9
                        self.put(self.mus, tb + e * QB / 2, lp(saw(bn, dur), 0.85) * np.exp(-tt(dur) * 6) * 0.25)
                    st = sum(lp(saw(note(m), 0.14, dt), 0.7) for m in tri for dt in (-0.004, 0.004))
                    self.put(self.mus, tb + QB / 2, st * np.exp(-tt(0.14) * 18) * 0.05)
    def blip(self, t0, high=True, amp=0.35):
        x = tt(0.16); f = note(88 if high else 81)
        self.put(self.vox, t0, (np.sin(2 * np.pi * f * x) + 0.3 * np.sin(4 * np.pi * f * x)) * np.exp(-x * 22) * amp)
    def pop(self, t0, amp=0.3):
        x = tt(0.12); f = 900 * np.exp(-x * 8) + 300
        self.put(self.vox, t0, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * 30) * amp)
    def thump(self, t0):
        x = tt(0.7)
        self.put(self.vox, t0, np.sin(2 * np.pi * np.cumsum(70 * np.exp(-x * 3) + 30) / SR) * np.exp(-x * 5) * 0.9)
    def whoosh(self, t0, amp=0.15):
        x = tt(0.35); n = lfilter([1, -1], [1, -0.3], rng.standard_normal(len(x)))
        self.put(self.vox, t0, n * np.sin(np.pi * x / 0.35) ** 2 * amp)
    def write(self, path):
        env = np.convolve(np.abs(self.vox) > 0.01, np.ones(int(0.15 * SR)) / int(0.15 * SR), mode="same")
        a = self.mus * (1 - 0.35 * np.clip(env * 3, 0, 1)) + self.vox
        a = a[:int(self.total * SR)]; a = a / max(1e-9, np.abs(a).max()) * 0.89
        wavfile.write(path, SR, (a * 32767).astype(np.int16))

def render(frame, total, wav, out):
    pr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                           "-shortest", out], stdin=subprocess.PIPE)
    for i in range(int(total * FPS)): pr.stdin.write(frame(i / FPS).tobytes())
    pr.stdin.close(); pr.wait()

def preview(frame, ts, path):
    ims = [frame(t).resize((360, 640)) for t in ts]
    o = Image.new("RGB", (360 * len(ims), 640))
    for i, im in enumerate(ims): o.paste(im, (i * 360, 0))
    o.save(path)

import os as _os
VOX_DIR = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "vox")
def _voice(self, t0, name, peak=0.62, pre=0.1):
    """VOICEVOX wav을 t0(첫 모라 시작 = 박)에 맞춰 넣는다. prePhonemeLength만큼 앞당김."""
    sr, a = wavfile.read(f"{VOX_DIR}/{name}.wav")
    a = a.astype(np.float64)
    if a.ndim > 1: a = a.mean(1)
    if sr != SR:
        from scipy.signal import resample_poly
        a = resample_poly(a, SR, sr)
    a = a / max(1e-9, np.abs(a).max()) * peak
    self.put(self.vox, max(0.0, t0 - pre), a)
Mix.voice = _voice
