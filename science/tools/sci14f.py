from scilib import *

SKIN = (240, 196, 160)
AIR = (120, 200, 255)    # 공기로 온 소리
BONE = (255, 170, 90)    # 뼈로 온 소리
EAR = (255, 236, 140)

def head(d, cx, cy, p, col=SKIN):
    """오른쪽을 보는 옆얼굴(단순 도형)"""
    d.ellipse((cx - 190, cy - 210, cx + 170, cy + 170), fill=col)          # 머리
    d.polygon([(cx + 150, cy - 40), (cx + 225, cy + 40), (cx + 150, cy + 60)], fill=col)  # 코
    d.rounded_rectangle((cx - 60, cy + 120, cx + 60, cy + 260), radius=30, fill=col)  # 목
    d.ellipse((cx + 70, cy - 70, cx + 100, cy - 40), fill=p["bg"])          # 눈
    d.line((cx + 110, cy + 110, cx + 160, cy + 105), fill=p["bg"], width=8)  # 입
    d.ellipse((cx - 70, cy - 40, cx - 10, cy + 50), fill=mixc((200, 140, 110), 1, col))  # 귀
    return (cx + 160, cy + 108), (cx - 40, cy + 5)   # 입, 귀

def ripple(d, x, y, r, col, w=8):
    d.ellipse((x - r, y - r, x + r, y + r), outline=col, width=w)

def two_paths(d, t, p, u):
    mouth, ear = head(d, 540, 960, p)
    # 1) 공기 길: 입 → 얼굴 밖으로 → 귀
    if u > 0.2 * QB:
        k = min(1, (u - 0.2 * QB) / (1.2 * QB))
        sx, sy = mouth[0] + 30, mouth[1]
        cx_, cy_ = 900, 560
        ex, ey = ear
        pts = []
        for i in range(41):
            s = i / 40
            pts.append(((1 - s) ** 2 * sx + 2 * (1 - s) * s * cx_ + s * s * ex,
                        (1 - s) ** 2 * sy + 2 * (1 - s) * s * cy_ + s * s * ey))
        n = max(2, int(41 * k))
        d.line(pts[:n], fill=AIR, width=12)
        hx, hy = pts[n - 1]
        d.ellipse((hx - 22, hy - 22, hx + 22, hy + 22), fill=AIR)
        if u > 1.0 * QB:
            a = pop_at(u, 1.0 * QB, 0.2)
            ctext(d, 1290, "① 공기 타고", F(BLACK, 56), AIR, a, bg=p["bg"], cx=290)
    # 2) 뼈 길: 머리 속 진동 → 귀
    if u > 1.8 * QB:
        for m in range(3):
            r = 30 + 110 * (((u - 1.8 * QB) * 1.5 + m / 3) % 1)
            ripple(d, mouth[0] - 90, mouth[1] - 40, r, BONE)
        a = pop_at(u, 2.2 * QB, 0.2)
        ctext(d, 1290, "② 머리뼈 타고", F(BLACK, 56), BONE, a, bg=p["bg"], cx=790)
    ripple(d, ear[0], ear[1], 52, EAR, 6)

def bars(d, x0, y0, lows, col, p, label, a=1.0):
    """음 높이별 크기 막대: 왼쪽=낮은 음, 오른쪽=높은 음"""
    for i, h in enumerate(lows):
        x = x0 + i * 62
        d.rectangle((x, y0 - h, x + 44, y0), fill=mixc(col, a, p["bg"]))
    d.line((x0 - 10, y0 + 6, x0 + 7 * 62, y0 + 6), fill=p["sub"], width=4)
    ctext(d, y0 + 50, label, F(BOLD, 40), p["sub"], a, bg=p["bg"], cx=x0 + 3.5 * 62 - 10)

def low_boost(d, t, p, u):
    base = [160, 170, 175, 170, 160, 150, 140, 130]
    k = ease((u - 0.8 * QB) / 0.8)
    boost = [base[i] + k * [190, 160, 120, 70, 30, 0, 0, 0][i] for i in range(8)]
    x0 = 300
    ctext(d, 640, "내 귀에 들리는 소리", F(BOLD, 48), p["fg"], bg=p["bg"])
    bars(d, x0, 1150, boost, BONE, p, "낮은 음 ←      → 높은 음")
    if u > 1.8 * QB:
        a = pop_at(u, 1.8 * QB, 0.2)
        ctext(d, 1300, "저음 부스트!", F(BLACK, 84), BONE, a, bg=p["bg"])

def phone(d, x, y, p):
    d.rounded_rectangle((x - 90, y - 170, x + 90, y + 170), radius=26, fill=(60, 66, 84))
    d.rounded_rectangle((x - 74, y - 140, x + 74, y + 130), radius=12, fill=(28, 30, 40))
    d.ellipse((x - 22, y - 30, x + 22, y + 14), fill=REDW)   # 녹음 버튼

def recorder(d, t, p, u):
    mouth, ear = head(d, 360, 880, p)
    phone(d, 860, 880, p)
    # 공기 소리는 폰까지 감
    for m in range(4):
        s = ((u * 0.9 + m / 4) % 1)
        x = mouth[0] + 40 + (680 - mouth[0]) * s
        d.arc((x - 40, 800, x + 40, 960), -60, 60, fill=AIR, width=10)
    # 뼈 소리는 머리 안에서만
    for m in range(2):
        r = 30 + 80 * (((u * 1.2) + m / 2) % 1)
        ripple(d, 380, 860, r, mixc(BONE, 0.6, SKIN))
    if u > 1.4 * QB:
        a = pop_at(u, 1.4 * QB, 0.2)
        ctext(d, 1170, "공기 O", F(BLACK, 64), AIR, a, bg=p["bg"], cx=860)
        ctext(d, 1170, "뼈 X", F(BLACK, 64), BONE, a, bg=p["bg"], cx=360)

def plug(d, t, p, u):
    mouth, ear = head(d, 540, 860, p)
    # 손가락으로 귀 막기
    k = ease(u / (0.6 * QB))
    fx = ear[0] - 160 + 120 * k
    d.rounded_rectangle((fx - 40, ear[1] - 30, fx + 60, ear[1] + 30), radius=28, fill=mixc((220, 170, 135), 1, SKIN))
    if u > 1.0 * QB:
        for m in range(3):
            r = 40 + 130 * (((u - 1.0 * QB) * 1.0 + m / 3) % 1)
            ripple(d, 540, 820, r, BONE, 10)
    if u > 1.8 * QB:
        a = pop_at(u, 1.8 * QB, 0.2)
        ctext(d, 1240, "웅웅~ = 뼈로 온 소리", F(BLACK, 66), BONE, a, bg=p["bg"])

S = [
    (DARK, [T(0, "녹음한 내 목소리", 104, "sub", 660, BOLD), T(1, "왜 이렇게 어색해?", 128, "fg", 820)], None),
    (DARK, [T(0, "흔한 생각:", 100, "sub", 680, BOLD), T(1, "폰 마이크가 별로?", 124, "fg", 830)], None),
    (YEL, [T(0, "땡!", 200, "fg", 460), T(1, "다른 건", 110, "sub", 780, BOLD), T(2, "내 귀 쪽임", 150, "fg", 930)], None, {"twist"}),
    (NAVY, [T(0, "말할 때 내 목소리는", 80, "fg", 300, BOLD), T(1, "두 길로 들어옴", 100, "acc", 420)], two_paths),
    (NAVY, [T(0, "머리뼈를 타고 오면", 80, "fg", 300, BOLD), T(1, "낮은 음이 커짐", 100, "acc", 420)], low_boost),
    (DARK, [T(0, "그래서 내 귀엔", 104, "sub", 680, BOLD), T(1, "더 굵고 낮게", 140, "fg", 840)], None),
    (NAVY, [T(0, "근데 녹음엔", 80, "fg", 300, BOLD), T(1, "공기 소리만 담김", 100, "acc", 420)], recorder),
    (DARK, [T(0, "그래서 녹음은", 104, "sub", 680, BOLD), T(1, "얇고 높게 들림", 136, "fg", 840)], None),
    (ORG, [T(0, "남들이 듣는 건", 110, "fg", 680, BOLD), T(1, "녹음 쪽 목소리", 136, "acc", 850)], None, {"final"}),
    (TEAL, [T(0, "귀 막고 말해보면", 96, "fg", 300, BOLD), T(1, "뼈 소리가 커짐", 100, "acc", 420)], plug),
    (DARK, [T(0, "다음엔 뭐 알려줄까?", 84, "fg", 780), T(2, "댓글로 신청", 100, "acc", 920)], None),
]
run_fast(S, "/home/claude/out/S14_녹음한내목소리가낯선이유_과학_빠른.mp4", "BIO · UNIT 14", foot="내 귀 = 공기 + 머리뼈 진동, 녹음 = 공기로 온 소리만")
