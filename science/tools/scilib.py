"""과학 쇼츠 공용 엔진: 마디=장면, 박=글자. beatlib 위에서 동작."""
import math
from PIL import Image, ImageDraw
from beatlib import *

DARK = dict(bg=BG, fg=WHITE, sub=GRAY, acc=ACC)
NAVY = dict(bg=(14, 20, 38), fg=WHITE, sub=(140, 155, 190), acc=ACC)
YEL = dict(bg=(255, 214, 64), fg=(18, 18, 20), sub=(110, 85, 20), acc=(18, 18, 20))
SKY = dict(bg=(58, 123, 213), fg=WHITE, sub=(205, 225, 255), acc=(255, 236, 140))
ORG = dict(bg=(232, 105, 46), fg=WHITE, sub=(255, 215, 190), acc=(255, 240, 160))
RED = dict(bg=(196, 42, 38), fg=WHITE, sub=(255, 200, 190), acc=(255, 236, 140))
TEAL = dict(bg=(18, 92, 96), fg=WHITE, sub=(170, 220, 215), acc=(255, 236, 140))
DEEP = dict(bg=(6, 22, 48), fg=WHITE, sub=(120, 150, 200), acc=(120, 220, 200))
PUR = (175, 120, 255); BLUE = (90, 160, 255); REDW = (255, 80, 70); GREEN = (90, 210, 110)
SPEC = [(255, 60, 60), (255, 150, 40), (255, 225, 50), (80, 210, 90), (60, 160, 255), (70, 90, 230), (160, 90, 230)]
EXTRA = dict(blue=BLUE, pur=PUR, red=REDW, green=GREEN)

def T(beat, text, size=120, col="fg", y=800, font=BLACK):
    return (beat, text, size, col, y, font)

def wave(d, y, lam, col, phase, amp=60, x0=90, x1=990, w=10, fn=None):
    pts = []
    for x in range(x0, x1, 5):
        v = math.sin(2 * math.pi * (x - x0) / lam - phase) if fn is None else fn(x, phase)
        pts.append((x, y + amp * v))
    if len(pts) > 1: d.line(pts, fill=col, width=w, joint="curve")

def arrow(d, x0, y0, x1, y1, col, w=8, head=22):
    d.line((x0, y0, x1, y1), fill=col, width=w)
    a = math.atan2(y1 - y0, x1 - x0)
    for s in (-1, 1):
        d.line((x1, y1, x1 - head * math.cos(a + s * 0.5), y1 - head * math.sin(a + s * 0.5)), fill=col, width=w)

def run(S, out, unit, foot=None):
    """S: [(팔레트, [T...], 그림함수 or None, {'twist'|'final'})]"""
    NB = len(S); TOTAL = NB * BAR

    def frame(t):
        bar = min(NB - 1, int(t // BAR)); u = t - bar * BAR
        pal, texts, draw, flags = (list(S[bar]) + [set()])[:4]
        flash = max(0.0, 1 - u / 0.18) * 0.12
        bg = mixc(WHITE, flash, pal["bg"])
        im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
        p2 = dict(pal); p2["bg"] = bg
        page = bar * 4 + int(u / QB) + 1
        f = F(BOLD, 34)
        d.text((60, 130), unit, font=f, fill=pal["sub"])
        pg = f"P.{page:03d}"; d.text((W - 60 - f.getlength(pg), 130), pg, font=f, fill=pal["sub"])
        d.line((60, 185, W - 60, 185), fill=pal["sub"], width=2)
        if foot: ctext(d, 1460, foot, F(REG, 32), pal["sub"], bg=bg)
        if draw: draw(d, t, p2, u)
        for beat, text, size, ck, y, font in texts:
            tb = beat * QB
            if u < tb: continue
            a = pop_at(u, tb, 0.14); hit = max(0.0, 1 - (u - tb) / 0.2)
            fnt = fit(text, int(size * (1 + 0.06 * hit)), font)
            sh = 26 * math.exp(-u * 6) * math.sin(u * 60) if "final" in flags else 0
            ctext(d, y, text, fnt, EXTRA.get(ck) or p2[ck], a, bg=bg, lift=40, cx=W / 2 + sh)
        return im

    mx = Mix(NB)
    drops = {}
    for b, sc in enumerate(S):
        fl = sc[3] if len(sc) > 3 else set()
        if "twist" in fl: drops[b] = 0
        if "final" in fl and b > 0: drops[b - 1] = 3
    mx.music(full_from=1, drops=drops)
    for b, sc in enumerate(S):
        fl = sc[3] if len(sc) > 3 else set()
        for beat, *_ in sc[1]: mx.pop(bt(b, beat), 0.25)
        if b > 0: mx.whoosh(bt(b, 0) - 0.12, 0.1)
        if fl & {"twist", "final"}: mx.thump(bt(b, 0))
    wav = out.split("/")[-1] + ".wav"; mx.write(wav)
    render(frame, TOTAL, wav, out)
    n = (NB + 1) // 2
    preview(frame, [bt(b, 3.8) for b in range(0, n)], out.split("/")[-1] + "_a.png")
    preview(frame, [bt(b, 3.8) for b in range(n, NB)], out.split("/")[-1] + "_b.png")
    print("ok", out, round(TOTAL, 2))


def run_fast(S, out, unit, foot=None):
    """빠른 버전: 글자 장면은 2박, 그림 장면('full' 표시)은 4박. 첫 장면은 첫 프레임부터 다 보임."""
    durs, starts, t0 = [], [], 0.0
    for sc in S:
        fl = sc[3] if len(sc) > 3 else set()
        d_ = 4 * QB if (sc[2] is not None or "full" in fl) else 2 * QB
        starts.append(t0); durs.append(d_); t0 += d_
    TOTAL = t0; NB = int(math.ceil(TOTAL / BAR - 1e-6))

    def idx(t):
        for i in range(len(S) - 1, -1, -1):
            if t >= starts[i]: return i
        return 0

    def frame(t):
        i = idx(min(t, TOTAL - 1e-3)); u = t - starts[i]; sp = 4 * QB / durs[i]
        pal, texts, draw, flags = (list(S[i]) + [set()])[:4]
        flash = max(0.0, 1 - u / 0.15) * 0.12 if i > 0 else 0
        bg = mixc(WHITE, flash, pal["bg"])
        im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
        p2 = dict(pal); p2["bg"] = bg
        page = int(t / QB) + 1
        f = F(BOLD, 34)
        d.text((60, 130), unit, font=f, fill=pal["sub"])
        pg = f"P.{page:03d}"; d.text((W - 60 - f.getlength(pg), 130), pg, font=f, fill=pal["sub"])
        d.line((60, 185, W - 60, 185), fill=pal["sub"], width=2)
        if foot: ctext(d, 1460, foot, F(REG, 32), pal["sub"], bg=bg)
        if draw: draw(d, t, p2, u * sp)
        for beat, text, size, ck, y, font in texts:
            tb = 0 if i == 0 else beat * QB / sp
            if u < tb: continue
            a = 1.0 if i == 0 else pop_at(u, tb, 0.1); hit = max(0.0, 1 - (u - tb) / 0.18)
            fnt = fit(text, int(size * (1 + 0.06 * hit)), font)
            sh = 26 * math.exp(-u * 6) * math.sin(u * 60) if "final" in flags else 0
            ctext(d, y, text, fnt, EXTRA.get(ck) or p2[ck], a, bg=bg, lift=30, cx=W / 2 + sh)
        return im

    mx = Mix(NB)
    drops = {}
    def bb(t): return int(t // BAR), round((t % BAR) / QB)
    for i, sc in enumerate(S):
        fl = sc[3] if len(sc) > 3 else set()
        if "twist" in fl:
            b, k = bb(starts[i]); drops[b] = k
        if "final" in fl:
            b, k = bb(starts[i] - QB); drops[b] = k
    mx.music(full_from=0, drops=drops)
    for i, sc in enumerate(S):
        fl = sc[3] if len(sc) > 3 else set(); sp = 4 * QB / durs[i]
        for beat, *_ in sc[1]:
            if i > 0: mx.pop(starts[i] + beat * QB / sp, 0.25)
        if i > 0: mx.whoosh(starts[i] - 0.12, 0.1)
        if fl & {"twist", "final"}: mx.thump(starts[i])
    mx.total = TOTAL
    wav = out.split("/")[-1] + ".wav"; mx.write(wav)
    render(frame, TOTAL, wav, out)
    ts = [starts[i] + durs[i] - 0.05 for i in range(len(S))]
    n = (len(ts) + 1) // 2
    preview(frame, ts[:n], out.split("/")[-1] + "_a.png")
    preview(frame, ts[n:], out.split("/")[-1] + "_b.png")
    print("ok", out, round(TOTAL, 2))
