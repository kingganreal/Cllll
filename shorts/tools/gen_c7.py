"""C. 같은 발음 다른 뜻 — BGM 박자 싱크. 소리 규칙: 모라음 개수 = 화면에 찍히는 박 수, 그 외는 마지막 '쿵'뿐."""
import math, json, sys
from PIL import Image, ImageDraw
from beatlib import *

cfg = json.load(open(sys.argv[1]))
A, B = cfg["a"], cfg["b"]
S_HOOK, S_A, S_B, S_CMP, S_PUN, S_OUT = 0, 1, 2, 3, 4, 6
NBARS = 7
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
        hit = max(0.0, 1 - (t % QB) / 0.2) if t < bt(0, 3) else 0
        if len(h) == 3:   # 상황형 훅: 장면 → 틀린 발음 → 망함
            ctext(d, 600, h[0], fit(h[0], 76, BOLD), GRAY)
            ctext(d, 720, h[1], fit(h[1], 130), WHITE)
            ctext(d, 900 - 8 * hit, h[2], fit(h[2], int(150 + 12 * hit)), ACC)
        else:
            ctext(d, 640, "이거 틀리면", F(BOLD, 76, KR), GRAY)
            ctext(d, 760, h[0], fit(h[0], 150), WHITE)
            ctext(d, 940 - 8 * hit, h[1], fit(h[1], int(150 + 12 * hit)), ACC)
        ctext(d, 1180, "소리 켜고 들어봐", F(BOLD, 50, KR), DIM)
        return im
    header(d, t)
    if t < bt(S_CMP):
        k = 0 if t < bt(S_B) else 1; s = (S_A, S_B)[k]; wd = (A, B)[k]
        ctext(d, 560, wd["pr"], F(BLACK, 90, KR), ACC)
        lo = pitch(d, wd, 820, t, bt(s, 0), spm=QB / 2)
        n = len(wd["mora"]); tn = bt(s, n / 2)
        ctext(d, lo + 230, f"{wd.get('tag') or str(n) + '박'} = {wd['mean']}", fit(f"{wd.get('tag') or str(n) + '박'} = {wd['mean']}", 70), (WHITE, ACC)[k], pop_at(t, tn))
        return im
    if t < bt(S_PUN):
        for i, (wd, y) in enumerate(((A, 540), (B, 1100))):
            t0 = bt(S_CMP, 2 * i)
            ctext(d, y - 40, wd["pr"], F(BOLD, 56, KR), GRAY)
            pitch(d, wd, y + 60, t, t0, 0.7, spm=QB / 4)
            n = len(wd["mora"])
            lab = wd["mean"]
            ctext(d, y + 300, lab, fit(lab, 90), (WHITE, ACC)[i], pop_at(t, t0 + n * QB / 4))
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
mx.music(full_from=0, drops={S_PUN + 1: 2})
EP = cfg["out"].split("/")[-1][:3].lower()
mx.voice(bt(0, 2), f"{EP}b_f")                        # 훅: 틀린 쪽 발음 미리 들려주기
for s, k, wd in ((S_A, "a", A), (S_B, "b", B)):
    for i, m in enumerate(wd["mora"]):
        mx.blip(bt(s, i / 2), m[1], amp=0.3)          # 8분음표마다 높낮이 삑
    mx.voice(bt(s, len(wd["mora"]) / 2), f"{EP}{k}_f")  # 바로 자연 발음
mx.voice(bt(S_CMP, 0), f"{EP}a_f"); mx.voice(bt(S_CMP, 2), f"{EP}b_f")
mx.thump(bt(S_PUN + 1, 2))
wav = cfg["out"].split("/")[-1] + ".wav"; mx.write(wav)
render(frame, TOTAL, wav, cfg["out"])
preview(frame, [0.03, bt(S_A, 3.5), bt(S_B, 3.5), bt(S_CMP, 3.9), bt(S_PUN + 1, 3), bt(S_OUT, 2)],
        cfg["out"].split("/")[-1] + ".png")
print("ok", round(TOTAL, 2))
