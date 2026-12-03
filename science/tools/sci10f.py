from scilib import *

SKIN = (232, 190, 160); BONE = (240, 232, 210); NERVE = (255, 214, 64)

def arm(d, t, p, u):
    # 어깨(위) → 팔꿈치 → 손 (옆에서 본 팔), 신경이 위에서부터 그려짐
    S, E, Hd = (420, 640), (560, 1010), (760, 1330)
    d.line((S, E), fill=SKIN, width=130); d.line((E, Hd), fill=SKIN, width=110)
    d.ellipse((E[0] - 65, E[1] - 65, E[0] + 65, E[1] + 65), fill=SKIN)
    d.ellipse((Hd[0] - 70, Hd[1] - 60, Hd[0] + 70, Hd[1] + 60), fill=SKIN)
    k = ease(u / (3 * QB))
    pts = [(S[0] - 30, S[1]), (E[0] - 30, E[1] + 20), (Hd[0] - 10, Hd[1] + 30)]
    seg1 = min(1, k * 2); seg2 = max(0, k * 2 - 1)
    (x0, y0), (x1, y1), (x2, y2) = pts
    d.line((x0, y0, x0 + (x1 - x0) * seg1, y0 + (y1 - y0) * seg1), fill=NERVE, width=14)
    if seg2 > 0: d.line((x1, y1, x1 + (x2 - x1) * seg2, y1 + (y2 - y1) * seg2), fill=NERVE, width=14)
    if u > 2 * QB:
        a = pop_at(u, 2 * QB)
        d.ellipse((E[0] - 95, E[1] - 45, E[0] - 25, E[1] + 25), outline=mixc(REDW, a, p["bg"]), width=8)
        d.text((E[0] - 330, E[1] - 30), "여기!", font=F(BLACK, 60), fill=mixc(REDW, a, p["bg"]))

def cross(d, t, p, u, squeeze=0.0):
    cx, cy = 480, 1050
    d.ellipse((cx - 230, cy - 230, cx + 230, cy + 230), fill=SKIN)          # 피부
    d.ellipse((cx - 190, cy - 190, cx + 150, cy + 150), fill=BONE)          # 뼈
    nx, ny = cx + 175, cy + 120
    rw, rh = 38 * (1 + squeeze * 0.8), 38 * (1 - squeeze * 0.6)
    d.ellipse((nx - rw, ny - rh, nx + rw, ny + rh), fill=NERVE)
    f = F(BOLD, 44)
    d.text((cx - 70, cy - 40), "뼈", font=F(BLACK, 70), fill=(120, 105, 80))
    a1 = pop_at(u, QB); a2 = pop_at(u, 2 * QB)
    d.line((nx + 30, ny + 20, 880, 1300), fill=mixc(NERVE, a1, p["bg"]), width=5)
    d.text((800, 1310), "신경", font=f, fill=mixc(NERVE, a1, p["bg"]))
    d.line((cx + 200, cy - 120, 880, 860), fill=mixc(p["sub"], a2, p["bg"]), width=5)
    d.text((760, 800), "피부 (얇음)", font=f, fill=mixc(p["sub"], a2, p["bg"]))

def cross0(d, t, p, u): cross(d, t, p, u)

def squash(d, t, p, u):
    hit = 2 * QB
    sq = ease((u - hit) / 0.12) * math.exp(-max(0, u - hit - 0.4) * 2) if u > hit else 0
    cross(d, t, p, 9, squeeze=sq)
    y = 640 + 330 * ease(u / hit)                                            # 모서리가 내려와서 쾅
    d.polygon([(560, y), (820, y), (690, y + 120)], fill=(200, 200, 205))
    if u > hit:
        for i in range(8):
            ang = i * math.pi / 4 + 0.3; r0, r1 = 60, 60 + 70 * ease((u - hit) / 0.2)
            d.line((655 + r0 * math.cos(ang), 1170 + r0 * math.sin(ang), 655 + r1 * math.cos(ang), 1170 + r1 * math.sin(ang)), fill=NERVE, width=8)

def signals(d, t, p, u):
    y = 1060
    d.line((110, y, 970, y), fill=NERVE, width=12)
    for i in range(6):
        x = 110 + ((u * 700 + i * 150) % 860)
        d.ellipse((x - 22, y - 22, x + 22, y + 22), fill=WHITE)
    d.text((110, y + 60), "팔꿈치", font=F(BOLD, 44), fill=p["sub"])
    s = "→ 손가락 쪽으로"; f = F(BOLD, 44); d.text((970 - f.getlength(s), y + 60), s, font=f, fill=p["sub"])

def hand(d, t, p, u):
    # 손바닥 쪽에서 본 오른손: 엄지(왼) … 새끼(오른)
    d.rounded_rectangle((300, 1020, 780, 1400), radius=60, fill=SKIN)
    fingers = [(230, 1060, 110, 230), (330, 780, 85, 270), (440, 740, 85, 300), (550, 760, 85, 280), (660, 830, 80, 220)]
    k = pop_at(u, QB)
    for i, (x, y, w, h) in enumerate(fingers):
        if i == 0:
            d.rounded_rectangle((x, y, x + w, y + h), radius=45, fill=SKIN); continue
        d.rounded_rectangle((x, y, x + w, y + h + 60), radius=40, fill=SKIN)
        if i == 4:
            d.rounded_rectangle((x, y, x + w, y + h + 60), radius=40, fill=mixc(NERVE, k, SKIN))
        if i == 3:
            d.rounded_rectangle((x + w // 2, y + 20, x + w, y + h + 60), radius=20, fill=mixc(NERVE, k, SKIN))
    d.rounded_rectangle((640, 1060, 780, 1300), radius=40, fill=mixc(NERVE, k * 0.8, SKIN))
    if u > 2 * QB:
        a = pop_at(u, 2 * QB)
        for j in range(3):
            x0 = 830 + j * 18; d.line((x0, 820 + j * 40, x0 + 60, 860 + j * 40), fill=mixc(NERVE, a, p["bg"]), width=8)

S = [
    (DARK, [T(0, "팔꿈치 끝을 박으면", 100, "sub", 660, BOLD), T(1, "왜 찌릿할까?", 150, "fg", 800)], None),
    (DARK, [T(0, "범인은 뼈가 아니라", 100, "fg", 680), T(2, "신경", 200, "acc", 820)], None),
    (NAVY, [T(0, "자신경", 110, "acc", 300), T(1, "목에서 새끼손가락까지", 64, "fg", 450, BOLD)], arm),
    (NAVY, [T(0, "팔꿈치 안쪽 튀어나온 뼈", 70, "fg", 300, BOLD), T(2, "바로 옆을 지나감", 90, "acc", 420)], cross0),
    (YEL, [T(0, "근데 여긴", 110, "sub", 660, BOLD), T(1, "근육 쿠션이", 140, "fg", 800), T(2, "거의 없음", 170, "fg", 960)], None),
    (DARK, [T(0, "박는 순간", 90, "fg", 300), T(2, "뼈랑 피부 사이에 꽉!", 90, "acc", 420)], squash),
    (NAVY, [T(0, "눌린 신경이", 100, "fg", 520), T(1, "멋대로 신호를 쏨", 110, "acc", 650)], signals),
    (DARK, [T(0, "잠깐,", 110, "sub", 600, BOLD), T(1, "박은 건 팔꿈치인데", 100, "fg", 740), T(2, "왜 손가락이 찌릿?", 120, "acc", 880)], None, {"twist"}),
    (NAVY, [T(0, "뇌는 신호가 오면", 84, "fg", 320, BOLD), T(1, "그 신경 끝에서 온 줄 앎", 80, "acc", 440)], hand),
    (DARK, [T(0, "그래서 새끼손가락이랑", 90, "fg", 640), T(1, "약지 절반이", 110, "fg", 770), T(2, "찌릿찌릿", 180, "acc", 920)], None),
    (ORG, [T(0, "= 신경", 170, "fg", 660), T(1, "직격", 240, "acc", 860), T(3, "영어로는 funny bone (웃긴 뼈)", 56, "sub", 1200, BOLD)], None, {"final"}),
    (DARK, [T(0, "다음엔 뭐 알려줄까?", 84, "fg", 780), T(2, "댓글로 신청", 100, "acc", 920)], None),
]
run_fast(S, "/home/claude/out/S10_팔꿈치찌릿_과학_빠른.mp4", "BODY · UNIT 10", foot="자신경 = 척골신경")
