from scilib import *

def molecule(d, cx, cy, ang, s=1.0, signs=True):
    """물 분자: O(빨강, −) + H 2개(흰색, +), H-O-H 약 104.5도"""
    ho = 70 * s
    for da in (-52.25, 52.25):
        a = math.radians(ang + da)
        hx, hy = cx + ho * math.cos(a), cy + ho * math.sin(a)
        d.line((cx, cy, hx, hy), fill=(200, 200, 205), width=int(10 * s))
        d.ellipse((hx - 24 * s, hy - 24 * s, hx + 24 * s, hy + 24 * s), fill=WHITE)
        if signs and s >= 0.9: d.text((hx - 10 * s, hy - 24 * s), "+", font=F(BLACK, int(36 * s)), fill=(30, 30, 30))
    d.ellipse((cx - 42 * s, cy - 42 * s, cx + 42 * s, cy + 42 * s), fill=REDW)
    if signs and s >= 0.9: d.text((cx - 12 * s, cy - 32 * s), "−", font=F(BLACK, int(50 * s)), fill=WHITE)

def mol_big(d, t, p, u):
    if u > QB: molecule(d, 540, 1050, 180, 1.8 * pop_at(u, QB, 0.2) + 0.01)
def mol_signs(d, t, p, u):
    molecule(d, 540, 1050, 180, 1.8)
    if u > 2 * QB:
        ctext(d, 1220, "산소 쪽 −  /  수소 쪽 +", F(BOLD, 52), p["sub"], pop_at(u, 2 * QB), bg=p["bg"])
def field(d, t, p, u):
    wave(d, 1000, 300, ACC, t * 8, amp=80)
    if u > 2 * QB:
        for i in range(6):
            x = 150 + i * 156; v = math.sin(2 * math.pi * (x - 90) / 300 - t * 8)
            arrow(d, x, 1250, x, 1250 - 90 * v, p["sub"], 6, 16)
GRID = [(200 + 230 * i, 820 + 230 * j) for j in range(3) for i in range(4)]
def flip(d, t, p, u):
    sgn = 1 if int(t / (QB / 2)) % 2 == 0 else -1
    for k, (x, y) in enumerate(GRID):
        molecule(d, x, y, 180 if sgn > 0 else 0, 0.8, signs=False)
    ctext(d, 1520 - 120, "전기장이 바뀔 때마다 휙휙 뒤집힘", F(BOLD, 48), p["sub"], bg=p["bg"])
def jitter(d, t, p, u):
    import random
    r = random.Random(int(t * 30))
    for k, (x, y) in enumerate(GRID):
        molecule(d, x + r.uniform(-18, 18), y + 90 + r.uniform(-18, 18), r.uniform(0, 360), 0.8, signs=False)
def food(d, t, p, u, show_in=False):
    x0, y0, x1, y1 = 190, 820, 890, 1320
    d.rounded_rectangle((x0, y0, x1, y1), radius=40, fill=(120, 80, 60))
    k = ease(u / 0.5) if not show_in else 1
    m = 110 * k
    d.rounded_rectangle((x0, y0, x1, y1), radius=40, outline=(255, 120, 60), width=int(max(1, m)))
    for i in range(5):
        y = y0 + 60 + i * 95
        arrow(d, 40, y, x0 + 20, y, ACC, 6, 16)
    ctext(d, y1 + 30, "겉 몇 cm만 직접 데워짐", F(BOLD, 46), p["sub"], k, bg=p["bg"])
    if show_in and u > QB:
        kk = ease((u - QB) / 0.5)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for a in range(0, 360, 45):
            r0 = 230; rr = 230 - 140 * kk
            ax, ay = math.cos(math.radians(a)), math.sin(math.radians(a)) * 0.7
            arrow(d, cx + r0 * ax, cy + r0 * ay, cx + rr * ax, cy + rr * ay, (255, 170, 90), 6, 14)
def food2(d, t, p, u): food(d, t, p, u, True)
def plate(d, t, p, u):
    d.ellipse((240, 1080, 840, 1200), fill=(225, 225, 230))
    d.ellipse((380, 980, 700, 1110), fill=(150, 95, 60))
    if u > QB:
        k = ease((u - QB) / 0.4)
        for x in (460, 540, 620):
            arrow(d, x, 1070, x, 1070 + 70 * k, (255, 150, 70), 7, 16)
def pizza(d, t, p, u):
    cx, cy, r = 540, 1150, 230
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(240, 190, 90))
    d.ellipse((cx - r * 0.5, cy - r * 0.5, cx + r * 0.5, cy + r * 0.5), fill=(120, 160, 230))
    ctext(d, cy - 28, "차가움", F(BOLD, 44), WHITE, bg=(120, 160, 230))
    ctext(d, cy + r + 20, "가장자리만 뜨거움", F(BOLD, 46), p["sub"], bg=p["bg"])

S = [
    (DARK, [T(0, "전자레인지는", 100, "sub", 700, BOLD), T(1, "어떻게 데울까?", 150, "fg", 830)], None),
    (DARK, [T(0, "비밀은", 90, "sub", 520, BOLD), T(1, "물 분자", 150, "fg", 640)], mol_big),
    (DARK, [T(0, "한쪽은 −, 한쪽은 +", 100, "fg", 560)], mol_signs),
    (NAVY, [T(0, "마이크로파 =", 90, "sub", 500, BOLD), T(1, "방향이 계속 바뀌는 전기장", 72, "fg", 620)], field),
    (NAVY, [T(0, "그때마다 물 분자가", 90, "fg", 500)], flip),
    (YEL, [T(0, "1초에", 110, "sub", 640, BOLD), T(1, "24억 5천만 번", 160, "fg", 790), T(3, "진동 (2.45GHz)", 80, "sub", 1010, BOLD)], None),
    (ORG, [T(0, "분자끼리 비비고 부딪혀서", 76, "fg", 500), T(2, "= 열", 150, "acc", 620)], jitter),
    (DARK, [T(0, "그래서 물기 많은 음식이", 84, "fg", 700), T(2, "뜨거워짐", 150, "acc", 840)], None),
    (DARK, [T(0, "잠깐,", 110, "sub", 700, BOLD), T(1, "그릇은 왜 뜨거워?", 130, "fg", 840)], None, {"twist"}),
    (DARK, [T(0, "대부분은 음식의 열이", 84, "fg", 500), T(2, "옮겨온 것", 120, "acc", 620)], plate),
    (DARK, [T(0, "그리고 하나 더", 84, "sub", 640, BOLD), T(1, "안쪽부터 익는다?", 120, "fg", 780), T(3, "땡! 아님", 130, "red", 960)], None),
    (NAVY, [T(0, "마이크로파는", 90, "fg", 560)], food),
    (NAVY, [T(0, "속은 열이 전달돼서 익음", 76, "fg", 560)], food2),
    (ORG, [T(0, "그래서 중간에", 90, "fg", 500), T(2, "한 번 섞으라는 것", 100, "acc", 620)], pizza),
    (RED, [T(0, "= 반만 차가운", 130, "fg", 700), T(1, "피자의 비밀", 160, "acc", 870)], None, {"final"}),
    (DARK, [T(0, "다음엔 뭐 알려줄까?", 84, "fg", 780), T(2, "댓글로 신청", 100, "acc", 920)], None),
]
run_fast(S, "/home/claude/out/S02_전자레인지원리_과학_빠른.mp4", "MICRO · UNIT 02")
