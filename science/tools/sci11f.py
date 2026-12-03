from scilib import *

NERVE = (255, 214, 64); KID = (205, 110, 110); GON = (150, 190, 255)
TOP, BOT = 640, 1400          # 몸통 위/아래
KY = 860                      # 콩팥 높이
GY = 1340                     # 내려온 위치

def body(d, p):
    d.rounded_rectangle((300, TOP, 780, BOT - 80), radius=120, outline=p["sub"], width=6)
    d.line((540, TOP + 20, 540, BOT - 120), fill=mixc(p["sub"], 0.5, p["bg"]), width=10)   # 척추
    for x in (430, 650):
        d.ellipse((x - 45, KY - 70, x + 45, KY + 70), fill=KID)
    f = F(BOLD, 38); d.text((700, KY - 20), "콩팥", font=f, fill=KID)

def gonads(d, y, col=GON):
    for x in (480, 600):
        d.ellipse((x - 32, y - 32, x + 32, y + 32), fill=col)

def born(d, t, p, u):
    body(d, p)
    gonads(d, KY + 110, mixc(GON, pop_at(u, QB), p["bg"]))

def descend(d, t, p, u):
    body(d, p)
    k = ease(u / (3 * QB)); y = KY + 110 + (GY - KY - 110) * k
    for x in (480, 600):
        d.line((x + (20 if x < 540 else -20), KY + 40, x, y), fill=NERVE, width=8)
    gonads(d, y)

def connected(d, t, p, u):
    descend(d, t, p, 9)
    a = 0.5 + 0.5 * math.sin(u * 8)
    for x in (480, 600):
        d.line((x + (20 if x < 540 else -20), KY + 40, x, GY), fill=mixc(WHITE, a, NERVE), width=12)

def hit(d, t, p, u):
    body(d, p);
    for x in (480, 600):
        d.line((x + (20 if x < 540 else -20), KY + 40, x, GY), fill=NERVE, width=8)
    gonads(d, GY)
    if u > QB:
        for i in range(5):
            s = ((u - QB) * 1.6 + i * 0.2) % 1
            for x in (480, 600):
                xx = x + ((20 if x < 540 else -20) - 0) * s; yy = GY - (GY - KY - 40) * s
                d.ellipse((xx - 14, yy - 14, xx + 14, yy + 14), fill=WHITE)
    if u > 2.5 * QB:
        a = pop_at(u, 2.5 * QB)
        d.ellipse((360, KY - 120, 720, KY + 200), outline=mixc(REDW, a, p["bg"]), width=10)

def merge(d, t, p, u):
    # 두 길이 척수에서 한 줄로 합쳐짐
    sx, sy = 540, 980
    k = ease(u / (2 * QB))
    for (x0, y0, lab, col) in ((170, 1300, "배", KID), (910, 1300, "고환", GON)):
        d.line((x0, y0, x0 + (sx - x0) * k, y0 + (sy - y0) * k), fill=col, width=14)
        d.text((x0 - 40, y0 + 20), lab, font=F(BLACK, 56), fill=col)
    if k >= 1:
        d.line((sx, sy, sx, 740), fill=WHITE, width=14)
        ctext(d, 650, "뇌: 어디서 온 거지?", F(BOLD, 50), p["sub"], pop_at(u, 2 * QB), bg=p["bg"])

S = [
    (DARK, [T(0, "거기 맞으면", 110, "sub", 660, BOLD), T(1, "왜 배까지 아플까?", 140, "fg", 800)], None),
    (DARK, [T(0, "답은 고환의", 110, "fg", 680), T(2, "고향", 200, "acc", 820)], None),
    (NAVY, [T(0, "고환은 원래", 80, "fg", 300, BOLD), T(1, "배 속, 콩팥 근처에서 생김", 74, "acc", 420)], born),
    (NAVY, [T(0, "태어나기 전에", 80, "fg", 300, BOLD), T(1, "아래로 이사함", 100, "acc", 420)], descend),
    (YEL, [T(0, "근데 신경은", 120, "sub", 660, BOLD), T(1, "고향에", 150, "fg", 800), T(2, "그대로 연결", 160, "fg", 960)], None),
    (NAVY, [T(0, "맞는 순간", 84, "fg", 300, BOLD), T(1, "신호가 배 쪽으로 올라감", 76, "acc", 420)], hit),
    (DARK, [T(0, "잠깐,", 110, "sub", 600, BOLD), T(1, "맞은 건 아래인데", 110, "fg", 740), T(2, "왜 배가 아파?", 130, "acc", 880)], None, {"twist"}),
    (NAVY, [T(0, "배랑 같은 길로", 84, "fg", 300, BOLD), T(1, "신호가 들어가서", 84, "acc", 410)], merge),
    (DARK, [T(0, "뇌가 헷갈려서", 100, "fg", 660), T(2, "배가 아프다고 느낌", 110, "acc", 800)], None),
    (ORG, [T(0, "= 연관통", 200, "acc", 720), T(2, "다른 곳이 같이 아픈 현상", 70, "fg", 980, BOLD)], None, {"final"}),
    (DARK, [T(0, "다음엔 뭐 알려줄까?", 84, "fg", 780), T(2, "댓글로 신청", 100, "acc", 920)], None),
]
run_fast(S, "/home/claude/out/S11_급소맞으면배아픈이유_과학_빠른.mp4", "BODY · UNIT 11", foot="심하게 붓거나 통증이 계속되면 병원으로")
