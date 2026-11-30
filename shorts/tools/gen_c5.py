"""C. 같은 발음 다른 뜻 — BGM 박자 싱크. 소리 규칙: 모라음 개수 = 화면에 찍히는 박 수, 그 외는 마지막 '쿵'뿐."""
import math, json, sys
from PIL import Image, ImageDraw
from beatlib import *

cfg = json.load(open(sys.argv[1]))
A, B = cfg["a"], cfg["b"]
S_HOOK, S_A, S_B, S_CMP, S_PUN, S_OUT = 0, 1, 3, 5, 7, 9
NBARS = 10
TOTAL = NBARS * BAR
def mix(c, a, bg=BG): return mixc(c, a, bg)
def pitch(d, word, y, t, t0, scale=1.0, hl_beat=None, spm=None):
    spm = spm or QB
    """t0부터 1박에 한 모라씩 찍힌다. hl_beat: 지금 울리는 모라 인덱스(커지는 효과)"""
    mora = word["mora"]; n = len(mora)
    step = 170 * scale; x0 = W / 2 - step * (n - 1) / 2
    hi, lo = y, y + 110 * scale
    pts = [(x0 + i * step, hi if m[1] else lo) for i, m in enumerate(mora)]
    for i in range(1, n):
        ti = t0 + i * spm
        if t < ti: break
        seg = ease((t - ti) / (spm * 0.5))
        (xa, ya), (xb, yb) = pts[i - 1], pts[i]
        d.line((xa, ya, xa + (xb - xa) * seg, ya + (yb - ya) * seg), fill=GRAY, width=int(8 * scale))
    for i, m in enumerate(mora):
        ti = t0 + i * spm
        if t < ti: continue
        p = pop_at(t, ti)
        hit = max(0.0, 1 - (t - ti) / 0.25)          # 박에 맞춰 순간 커짐
        col = ACC if m[2] else WHITE
        x, yy = pts[i]
        r = (16 + 14 * hit) * scale * p
        d.ellipse((x - r, yy - r, x + r, yy + r), fill=col)
        fs = int((110 + 26 * hit) * scale)
        ctext(d, lo + 60 * scale - 13 * hit * scale, m[0], F(BLACK, fs, JP), col, p, cx=x)
    return lo

def header(d, t):
    sub = f"같은 '{A['pr']}'인데" if A['pr'] == B['pr'] else f"'{A['pr']}' vs '{B['pr']}'"
    ctext(d, 190, sub, F(BOLD, 60, KR), GRAY)
    ctext(d, 280, "뭐가 다를까?", F(BLACK, 110, KR), WHITE)


def frame(t):
    # 마디 첫 박마다 배경이 살짝 밝아졌다 돌아옴
    flash = max(0.0, 1 - (t % BAR) / 0.3) * 0.06 if bt(S_A) <= t < bt(S_OUT) else 0
    bg = tuple(int(c + 255 * flash) for c in BG)
    im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
    if t < bt(S_OUT): beat_bar(d, t)
    ctext(d, 1640, "표준어(도쿄) 기준", F(REG, 34, KR), DIM)
    if t < bt(S_A):
        h = cfg["hook"]
        ctext(d, 700, "이거 틀리면", F(BOLD, 72, KR), GRAY, pop_at(t, bt(0, 0)))
        ctext(d, 810, h[0], fit(h[0], 140), WHITE, pop_at(t, bt(0, 1)))
        ctext(d, 980, h[1], fit(h[1], 140), ACC, pop_at(t, bt(0, 2)))
        return im
    header(d, t)
    if t < bt(S_CMP):
        k = 0 if t < bt(S_B) else 1; s = (S_A, S_B)[k]; wd = (A, B)[k]
        ctext(d, 560, wd["pr"], F(BLACK, 90, KR), ACC, pop_at(t, bt(s, 0)))
        lo = pitch(d, wd, 820, t, bt(s, 1))
        n = len(wd["mora"]); tn = bt(s, 1 + n)
        ctext(d, lo + 230, wd.get("tag") or f"{n}박", F(BOLD, 56, KR), GRAY, pop_at(t, tn))
        ctext(d, 1330, "= ?", F(BLACK, 90, KR), GRAY, pop_at(t, tn + QB))
        return im
    if t < bt(S_PUN):
        for i, (wd, y) in enumerate(((A, 540), (B, 1100))):
            s = S_CMP + i
            ctext(d, y - 40, wd["pr"], F(BOLD, 56, KR), GRAY)
            if t >= bt(s): pitch(d, wd, y + 60, t, bt(s, 0), 0.7, spm=QB / 2)
            n = len(wd["mora"])
            lab = f"{wd.get('tag') or str(n) + '박'} = {wd['mean']}"
            ctext(d, y + 300, lab, fit(lab, 80), (WHITE, ACC)[i], pop_at(t, bt(s, n / 2 + 0.5)))
        ctext(d, 520, "×2 속도", F(BOLD, 40, KR), ACC, cx=W - 150)
        return im
    if t < bt(S_OUT):
        (p1, s1), (p2, s2) = cfg["punch"]
        ctext(d, 600, p1, fit(p1, 80), WHITE, pop_at(t, bt(S_PUN, 0)))
        ctext(d, 710, s1, fit(s1, 64, BOLD), GRAY, pop_at(t, bt(S_PUN, 2)))
        ctext(d, 940, p2, fit(p2, 80), WHITE, pop_at(t, bt(S_PUN + 1, 0)))
        k = t - bt(S_PUN + 1, 2)
        sh = 22 * math.exp(-max(k, 0) * 6) * math.sin(k * 60) if k > 0 else 0
        ctext(d, 1050, s2, fit(s2, 100), ACC, 1.0 if k > 0 else 0, cx=W / 2 + sh)
        return im
    # 아웃트로
    (p1, s1), (p2, s2) = cfg["punch"]
    ctext(d, 940, p2, fit(p2, 80), DIM)
    ctext(d, 1050, s2, fit(s2, 100), ACC)
    ctext(d, 1300, "다음 편: 댓글로 신청", F(BOLD, 52, KR), GRAY, pop_at(t, bt(S_OUT, 0)))
    return im

mx = Mix(NBARS)
mx.music(full_from=1, drops={S_PUN + 1: 2})
EP = cfg["out"].split("/")[-1][:3].lower()
for s, k, wd in ((S_A, "a", A), (S_B, "b", B)):
    for i, m in enumerate(wd["mora"]):
        mx.blip(bt(s, 1 + i), m[1], amp=0.3)          # 느린 구간: 높낮이 삑만
    mx.voice(bt(s, 1 + len(wd["mora"])), f"{EP}{k}_f")  # 그래프 끝나면 자연 발음 한 번
for s, k in ((S_CMP, "a"), (S_CMP + 1, "b")):
    mx.voice(bt(s, 0), f"{EP}{k}_f")
mx.thump(bt(S_PUN + 1, 2))
wav = cfg["out"].split("/")[-1] + ".wav"; mx.write(wav)
render(frame, TOTAL, wav, cfg["out"])
preview(frame, [bt(0, 3), bt(S_A, 1 + len(A["mora"]) + 0.5), bt(S_B, 1 + len(B["mora"]) + 0.5), bt(S_CMP + 1, 3.9), bt(S_PUN + 1, 3)],
        cfg["out"].split("/")[-1] + ".png")
print("ok", round(TOTAL, 2))
