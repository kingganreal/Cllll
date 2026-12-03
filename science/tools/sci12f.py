from scilib import *

ONI = (236, 214, 170); ONI_D = (190, 160, 110)   # 양파 속살
ENZ = (120, 220, 200)    # 효소
RAW = (255, 150, 60)     # 재료(황 화합물)
GAS = (255, 236, 140)    # 눈물 기체
STEEL = (200, 205, 215)

CELLS = [(230 + 155 * i, 760 + 150 * j) for j in range(4) for i in range(5)]

def cell(d, x, y, broken, k=1.0, p=None):
    """양파 세포: 평소엔 효소(초록)와 재료(주황)가 따로 들어 있음"""
    d.rounded_rectangle((x - 66, y - 62, x + 66, y + 62), radius=18, fill=ONI, outline=ONI_D, width=5)
    if not broken:
        d.ellipse((x - 46, y - 30, x - 6, y + 10), fill=ENZ)
        d.rounded_rectangle((x + 4, y - 20, x + 46, y + 30), radius=12, fill=RAW)
    else:
        for s in range(6):
            a = s * 1.05 + x * 0.01
            r = 18 + 30 * k
            cx, cy = x + r * math.cos(a), y + r * math.sin(a)
            c = ENZ if s % 2 else RAW
            d.ellipse((cx - 10, cy - 10, cx + 10, cy + 10), fill=c)

def knife(d, x, y):
    d.polygon([(x - 260, y - 14), (x + 200, y - 14), (x + 260, y + 34), (x - 260, y + 34)], fill=STEEL)
    d.rounded_rectangle((x - 420, y - 22, x - 250, y + 40), radius=16, fill=(70, 50, 40))

def cut(d, t, p, u):
    k = ease(u / (2 * QB))
    ky = 700 + 330 * k
    for (x, y) in CELLS:
        hit = y < ky + 20 and abs(x - 540) < 340
        cell(d, x, y, hit and u > QB * 0.3, ease((u - QB * 0.3) / 0.6), p)
    knife(d, 560, ky - 60)

def react(d, t, p, u):
    # 효소 + 재료 -> 눈물 기체
    k = ease(u / (1.5 * QB))
    d.ellipse((150 + 160 * k, 880, 330 + 160 * k, 1060), fill=ENZ)
    ctext(d, 1090, "효소", F(BOLD, 52), ENZ, bg=p["bg"], cx=240 + 160 * k)
    d.rounded_rectangle((750 - 160 * k, 890, 930 - 160 * k, 1050), radius=30, fill=RAW)
    ctext(d, 1090, "재료", F(BOLD, 52), RAW, bg=p["bg"], cx=840 - 160 * k)
    if u > 1.6 * QB:
        a = pop_at(u, 1.6 * QB, 0.2)
        for i in range(9):
            s = ((u - 1.6 * QB) * 0.8 + i / 9) % 1
            gx = 540 + 220 * math.sin(i * 2.1 + s * 4)
            gy = 960 - 300 * s
            r = 14 + 10 * (i % 3)
            d.ellipse((gx - r, gy - r, gx + r, gy + r), fill=mixc(GAS, a * (1 - s * 0.5), p["bg"]))
        ctext(d, 1220, "눈물 기체 탄생!", F(BLACK, 72), GAS, a, bg=p["bg"])

def eye(d, cx, cy, p, tear=0.0):
    d.ellipse((cx - 220, cy - 110, cx + 220, cy + 110), fill=WHITE)
    d.ellipse((cx - 80, cy - 80, cx + 80, cy + 80), fill=(90, 150, 220))
    d.ellipse((cx - 36, cy - 36, cx + 36, cy + 36), fill=(15, 15, 20))
    d.arc((cx - 240, cy - 150, cx + 240, cy + 130), 200, 340, fill=p["sub"], width=10)
    if tear > 0:
        ty = cy + 110 + 200 * tear
        d.ellipse((cx + 120, ty - 30, cx + 170, ty + 30), fill=BLUE)
        d.polygon([(cx + 122, ty - 10), (cx + 145, ty - 60), (cx + 168, ty - 10)], fill=BLUE)

def fly(d, t, p, u):
    eye(d, 540, 760, p, ease((u - 2.6 * QB) / 0.5) if u > 2.6 * QB else 0)
    for i in range(10):
        s = (u * 0.55 + i / 10) % 1
        gx = 540 + (i - 4.5) * 70 * (1 - s)
        gy = 1250 - (1250 - 880) * s
        r = 14 + 8 * (i % 3)
        d.ellipse((gx - r, gy - r, gx + r, gy + r), fill=GAS)
    # 양파 조각
    d.pieslice((330, 1180, 750, 1440), 180, 360, fill=ONI, outline=ONI_D, width=6)
    if u > 1.5 * QB:
        a = pop_at(u, 1.5 * QB)
        for j in range(5):
            ang = math.pi + j * math.pi / 4
            x0, y0 = 540 + 130 * math.cos(ang), 760 + 130 * math.sin(ang) * 0.6
            d.line((x0, y0, x0 + 60 * math.cos(ang), y0 + 60 * math.sin(ang) * 0.6), fill=mixc(REDW, a, p["bg"]), width=10)

def tips(d, t, p, u):
    # 왼쪽: 잘 드는 칼, 오른쪽: 차갑게
    a1 = pop_at(u, 0.0, 0.2)
    d.polygon([(110, 900), (470, 900), (510, 950), (110, 950)], fill=mixc(STEEL, a1, p["bg"]))
    d.rounded_rectangle((40, 892, 130, 958), radius=14, fill=mixc((70, 50, 40), a1, p["bg"]))
    ctext(d, 1010, "잘 드는 칼", F(BLACK, 64), p["acc"], a1, bg=p["bg"], cx=290)
    ctext(d, 1100, "세포가 덜 터짐", F(BOLD, 44), p["sub"], a1, bg=p["bg"], cx=290)
    if u > 2 * QB:
        a2 = pop_at(u, 2 * QB, 0.2)
        cx, cy = 800, 910
        for k in range(6):
            ang = k * math.pi / 3
            d.line((cx, cy, cx + 90 * math.cos(ang), cy + 90 * math.sin(ang)), fill=mixc((170, 220, 255), a2, p["bg"]), width=12)
        ctext(d, 1010, "차갑게 썰기", F(BLACK, 64), p["acc"], a2, bg=p["bg"], cx=800)
        ctext(d, 1100, "기체가 덜 날림", F(BOLD, 44), p["sub"], a2, bg=p["bg"], cx=800)

S = [
    (DARK, [T(0, "양파 썰면", 120, "sub", 660, BOLD), T(1, "왜 눈물 날까?", 150, "fg", 820)], None),
    (DARK, [T(0, "흔한 생각:", 100, "sub", 680, BOLD), T(1, "양파 냄새 때문?", 130, "fg", 830)], None),
    (YEL, [T(0, "땡!", 200, "fg", 460), T(1, "그 기체는 원래", 110, "sub", 780, BOLD), T(2, "양파 속에 없음", 140, "fg", 930)], None, {"twist"}),
    (NAVY, [T(0, "칼질하는 순간", 84, "fg", 300, BOLD), T(1, "세포가 터짐", 100, "acc", 420)], cut),
    (NAVY, [T(0, "따로 있던 둘이", 84, "fg", 300, BOLD), T(1, "섞이면서 반응", 100, "acc", 420)], react),
    (DARK, [T(0, "이름하여", 100, "sub", 680, BOLD), T(1, "프로판티알 S-옥사이드", 96, "acc", 830)], None),
    (NAVY, [T(0, "공기로 날아가", 84, "fg", 300, BOLD), T(1, "눈 신경을 자극", 100, "acc", 420)], fly),
    (DARK, [T(0, "뇌: 뭐가 들어왔다!", 96, "fg", 680), T(2, "눈물로 씻어내!", 120, "acc", 830)], None),
    (ORG, [T(0, "= 양파의 방어무기", 120, "acc", 720), T(2, "먹히지 않으려는 화학 방어", 66, "fg", 900, BOLD)], None, {"final"}),
    (TEAL, [T(0, "덜 우는 법", 110, "fg", 340)], tips),
    (DARK, [T(0, "다음엔 뭐 알려줄까?", 84, "fg", 780), T(2, "댓글로 신청", 100, "acc", 920)], None),
]
run_fast(S, "/home/claude/out/S12_양파썰면눈물나는이유_과학_빠른.mp4", "CHEM · UNIT 12", foot="눈이 심하게 따갑고 오래가면 물로 씻고 병원으로")
