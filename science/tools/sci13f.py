from scilib import *

MINT = (110, 230, 170)   # 멘톨
COLD = (150, 210, 255)   # 차가움
NERVE = (255, 214, 120)  # 신경
GATE = (200, 205, 225)
CHILI = (255, 80, 60)

GX = [220, 400, 580, 760]  # 센서 위치

def gate(d, x, y, op, p, col=GATE):
    """센서(문): op 0=닫힘, 1=열림"""
    d.rounded_rectangle((x - 60, y - 70, x - 30, y + 70), radius=10, fill=col)
    d.rounded_rectangle((x + 30, y - 70, x + 60, y + 70), radius=10, fill=col)
    w = 30 * (1 - op)
    if w > 1:
        d.rectangle((x - 30, y - 50, x - 30 + w, y + 50), fill=mixc(col, 0.7, p["bg"]))
        d.rectangle((x + 30 - w, y - 50, x + 30, y + 50), fill=mixc(col, 0.7, p["bg"]))

def nerve(d, y, p, sig=None):
    d.line((120, y, 960, y), fill=NERVE, width=14)
    d.ellipse((900, y - 50, 1000, y + 50), fill=NERVE)
    ctext(d, y + 90, "→ 뇌로", F(BOLD, 44), NERVE, bg=p["bg"], cx=900)
    if sig is not None:
        x = 160 + 760 * (sig % 1)
        d.ellipse((x - 30, y - 30, x + 30, y + 30), fill=WHITE)

def thermo(d, x, y, p, level=0.6, col=REDW):
    d.rounded_rectangle((x - 22, y - 200, x + 22, y + 60), radius=22, fill=WHITE)
    d.ellipse((x - 44, y + 30, x + 44, y + 118), fill=col)
    h = 240 * level
    d.rectangle((x - 10, y + 50 - h, x + 10, y + 60), fill=col)

def leaf(d, x, y, r, col):
    d.ellipse((x - r, y - r * 0.6, x + r, y + r * 0.6), fill=col)
    d.line((x - r, y, x + r, y), fill=mixc((30, 90, 60), 1, col), width=4)

def sensor(d, t, p, u):
    # 차가운 알갱이가 오면 문이 열리고 신호가 뇌로
    ctext(d, 600, "입 속 신경 끝", F(BOLD, 52), p["sub"], bg=p["bg"])
    k = ease((u - 1.2 * QB) / 0.4)
    for i, x in enumerate(GX):
        s = ((u * 0.6 + i * 0.25) % 1)
        cy = 700 + 220 * min(1, u / (1.2 * QB))
        d.ellipse((x - 18, cy - 18, x + 18, cy + 18), fill=COLD)
        gate(d, x, 1000, k, p)
    nerve(d, 1150, p, sig=(u - 1.4 * QB) * 0.9 if u > 1.4 * QB else None)
    if u > 2.2 * QB:
        a = pop_at(u, 2.2 * QB, 0.2)
        ctext(d, 1300, "이름: TRPM8", F(BLACK, 76), p["acc"], a, bg=p["bg"])

def menthol(d, t, p, u):
    # 멘톨이 붙으면 차갑지 않아도 문이 열림. 온도계는 그대로
    thermo(d, 960, 820, p, 0.6)
    ctext(d, 970, "온도 그대로", F(BOLD, 36), p["sub"], bg=p["bg"], cx=960)
    k = ease((u - 1.0 * QB) / 0.4)
    for i, x in enumerate(GX):
        mx = x + (1 - min(1, u / (1.0 * QB))) * (-250 + i * 40)
        my = 700 + 200 * min(1, u / (1.0 * QB))
        leaf(d, mx, my, 40, MINT)
        gate(d, x, 1000, k, p)
    nerve(d, 1150, p, sig=(u - 1.2 * QB) * 1.1 if u > 1.2 * QB else None)
    if u > 2.0 * QB:
        a = pop_at(u, 2.0 * QB, 0.2)
        ctext(d, 1300, "뇌: 차갑다!", F(BLACK, 84), COLD, a, bg=p["bg"])

def water(d, t, p, u):
    # 이미 반쯤 열린 문 + 물 → 신호 폭발
    ctext(d, 590, "멘톨로 예민해진 센서", F(BOLD, 48), MINT, bg=p["bg"])
    k = 0.5 + 0.5 * ease((u - 1.2 * QB) / 0.3)
    for i, x in enumerate(GX):
        gate(d, x, 1000, k, p)
        leaf(d, x, 880, 28, MINT)
    if u > 0.6 * QB:
        for j in range(14):
            s = ((u - 0.6 * QB) * 0.9 + j / 14) % 1
            wx = 180 + (j * 53) % 640
            wy = 690 + 220 * s
            d.ellipse((wx - 12, wy - 16, wx + 12, wy + 16), fill=mixc(BLUE, 0.9, p["bg"]))
    if u > 1.4 * QB:
        nerve(d, 1150, p)
        for m in range(3):
            x = 160 + 760 * (((u - 1.4 * QB) * 1.2 + m * 0.33) % 1)
            d.ellipse((x - 30, 1120, x + 30, 1180), fill=WHITE)
    else:
        nerve(d, 1150, p)
    if u > 2.2 * QB:
        a = pop_at(u, 2.2 * QB, 0.2)
        ctext(d, 1300, "얼음물인 줄!", F(BLACK, 84), COLD, a, bg=p["bg"])

def compare(d, t, p, u):
    a1 = pop_at(u, 0.0, 0.2)
    leaf(d, 290, 800, 90, mixc(MINT, a1, p["bg"]))
    ctext(d, 960, "민트 멘톨", F(BLACK, 62), p["fg"], a1, bg=p["bg"], cx=290)
    ctext(d, 1050, "차가움 센서 속임", F(BOLD, 44), COLD, a1, bg=p["bg"], cx=290)
    if u > 2 * QB:
        a2 = pop_at(u, 2 * QB, 0.2)
        c = mixc(CHILI, a2, p["bg"])
        d.polygon([(700, 720), (760, 700), (900, 880), (870, 900)], fill=c)
        d.ellipse((690, 690, 760, 740), fill=mixc(GREEN, a2, p["bg"]))
        ctext(d, 960, "고추 캡사이신", F(BLACK, 62), p["fg"], a2, bg=p["bg"], cx=790)
        ctext(d, 1050, "뜨거움 센서 속임", F(BOLD, 44), CHILI, a2, bg=p["bg"], cx=790)

S = [
    (DARK, [T(0, "민트 먹고 물 마시면", 100, "sub", 660, BOLD), T(1, "왜 얼음물 같지?", 136, "fg", 820)], None),
    (DARK, [T(0, "흔한 생각:", 100, "sub", 680, BOLD), T(1, "민트가 입을 식힌다?", 120, "fg", 830)], None),
    (YEL, [T(0, "땡!", 200, "fg", 460), T(1, "입 온도는", 110, "sub", 780, BOLD), T(2, "그대로임", 150, "fg", 930)], None, {"twist"}),
    (NAVY, [T(0, "입 속엔", 84, "fg", 300, BOLD), T(1, "차가움 센서가 있음", 96, "acc", 420)], sensor),
    (NAVY, [T(0, "멘톨이 센서에 붙으면", 80, "fg", 300, BOLD), T(1, "차갑지 않아도 열림", 96, "acc", 420)], menthol),
    (DARK, [T(0, "= 뇌를 속이는", 110, "fg", 680), T(1, "가짜 차가움", 140, "acc", 840)], None),
    (NAVY, [T(0, "여기에 물을 마시면", 80, "fg", 300, BOLD), T(1, "신호가 확 커짐", 100, "acc", 420)], water),
    (DARK, [T(0, "그래서 그냥 물도", 100, "sub", 680, BOLD), T(1, "더 차갑게 느껴짐", 120, "fg", 830)], None),
    (ORG, [T(0, "차가운 게 아니라", 110, "fg", 680, BOLD), T(1, "차갑다는 착각", 140, "acc", 850)], None, {"final"}),
    (TEAL, [T(0, "고추는 정반대", 110, "fg", 340)], compare),
    (DARK, [T(0, "다음엔 뭐 알려줄까?", 84, "fg", 780), T(2, "댓글로 신청", 100, "acc", 920)], None),
]
run_fast(S, "/home/claude/out/S13_민트먹고물마시면차가운이유_과학_빠른.mp4", "BIO · UNIT 13", foot="멘톨은 입 온도를 바꾸지 않고, 차가움 신호만 켭니다")
