from scilib import *

SKIN = (240, 196, 160)
SKIN_D = (205, 150, 120)
VES = (220, 60, 70)       # 혈관
NERVE = (255, 236, 140)   # 신경 신호
WATER = (90, 170, 255)

def finger(d, cx, top, bot, w, col=SKIN, wrinkle=0.0, p=None):
    """세로 손가락(끝이 위). wrinkle 0~1 이면 손끝 마디에 주름 곡선"""
    d.rounded_rectangle((cx - w // 2, top, cx + w // 2, bot), radius=w // 2, fill=col)
    d.ellipse((cx - w // 2 + 18, top + 22, cx + w // 2 - 18, top + 120), fill=mixc((255, 235, 220), 0.6, col))  # 손톱 자리 하이라이트
    if wrinkle > 0:
        lc = mixc(SKIN_D, wrinkle, col)
        for i in range(7):
            y = top + 150 + i * 30
            amp = 10 * wrinkle
            pts = [(cx - w // 2 + 14 + k * (w - 28) / 12,
                    y + amp * math.sin(k * 1.3 + i)) for k in range(13)]
            d.line(pts, fill=lc, width=6)

def cross(d, t, p, u):
    """손끝 단면: 물 → 신경 신호 → 혈관 수축"""
    cx, cy = 540, 900
    # 물
    for i in range(3):
        y = 560 + i * 26 + 8 * math.sin(u * 4 + i)
        d.arc((150, y, 930, y + 60), 200, 340, fill=WATER, width=6)
    # 피부 단면(둥근 손끝)
    d.rounded_rectangle((200, 640, 880, 1260), radius=260, fill=SKIN)
    # 신경(왼쪽에서 들어옴)
    d.line((120, 1180, 360, 1020, 540, 960), fill=(250, 230, 160), width=12)
    if u > 0.5 * QB:
        s = ((u - 0.5 * QB) * 1.6) % 1
        px = 120 + 420 * s
        py = 1180 - 220 * s
        d.ellipse((px - 22, py - 22, px + 22, py + 22), fill=NERVE)
    # 혈관 3개: 시간이 지나면 가늘어짐
    k = ease((u - 1.4 * QB) / (1.0 * QB))
    for i, x in enumerate((380, 540, 700)):
        r = int(52 - 32 * k)
        d.ellipse((x - r, 860 - r + (i % 2) * 60, x + r, 860 + r + (i % 2) * 60), fill=VES)
    if u > 1.0 * QB:
        a = pop_at(u, 1.0 * QB, 0.2)
        ctext(d, 1330, "① 신경 신호", F(BLACK, 56), NERVE, a, bg=p["bg"], cx=290)
    if u > 2.0 * QB:
        a = pop_at(u, 2.0 * QB, 0.2)
        ctext(d, 1330, "② 혈관 쪼그라듦", F(BLACK, 56), VES, a, bg=p["bg"], cx=760)

def shrink(d, t, p, u):
    """속이 줄면 겉피부가 접혀 주름"""
    k = ease((u - 0.6 * QB) / (1.2 * QB))
    finger(d, 540, 600, 1220, 300, wrinkle=k, p=p)
    if u > 2.0 * QB:
        a = pop_at(u, 2.0 * QB, 0.2)
        ctext(d, 1320, "속이 줄어 → 겉이 접힘", F(BLACK, 64), p["acc"], a, bg=p["bg"])

def nerve_test(d, t, p, u):
    """신경 멀쩡 vs 신경 다침"""
    k = ease((u - 0.4 * QB) / (1.0 * QB))
    finger(d, 330, 610, 1100, 240, wrinkle=k, p=p)
    finger(d, 750, 610, 1100, 240, wrinkle=0, p=p)
    # 다친 신경 표시(끊긴 선)
    d.line((690, 1160, 740, 1120), fill=(250, 230, 160), width=12)
    d.line((770, 1100, 820, 1060), fill=(250, 230, 160), width=12)
    ctext(d, 1190, "신경 OK", F(BOLD, 48), p["sub"], bg=p["bg"], cx=330)
    ctext(d, 1190, "신경 다침", F(BOLD, 48), p["sub"], bg=p["bg"], cx=750)
    if u > 1.6 * QB:
        a = pop_at(u, 1.6 * QB, 0.2)
        ctext(d, 1300, "쭈글", F(BLACK, 72), GREEN, a, bg=p["bg"], cx=330)
        ctext(d, 1300, "매끈", F(BLACK, 72), REDW, a, bg=p["bg"], cx=750)

def grip(d, t, p, u):
    """젖은 물건 잡기 가설(타이어 홈처럼)"""
    finger(d, 540, 610, 1120, 280, wrinkle=1.0, p=p)
    # 물방울 빠져나가는 홈
    for i in range(4):
        s = ((u * 1.2 + i / 4) % 1)
        x = 380 - 40 * s
        y = 760 + i * 60 + 30 * s
        d.ellipse((x - 14, y - 14, x + 14, y + 14), fill=WATER)
        x2 = 700 + 40 * s
        d.ellipse((x2 - 14, y - 14, x2 + 14, y + 14), fill=WATER)
    if u > 1.2 * QB:
        a = pop_at(u, 1.2 * QB, 0.2)
        ctext(d, 1220, "타이어 홈처럼 물 빼기?", F(BLACK, 60), p["acc"], a, bg=p["bg"])
    if u > 2.2 * QB:
        a = pop_at(u, 2.2 * QB, 0.2)
        ctext(d, 1310, "(아직 학자들끼리 논쟁 중)", F(BOLD, 46), p["sub"], a, bg=p["bg"])

S = [
    (DARK, [T(0, "목욕 오래 하면", 104, "sub", 660, BOLD), T(1, "손가락 왜 쭈글?", 132, "fg", 820)], None),
    (DARK, [T(0, "흔한 생각:", 100, "sub", 680, BOLD), T(1, "피부가 물 먹고 불어서?", 100, "fg", 830)], None),
    (YEL, [T(0, "땡!", 200, "fg", 460), T(1, "범인은", 110, "sub", 780, BOLD), T(2, "신경임", 160, "fg", 930)], None, {"twist"}),
    (NAVY, [T(0, "물에 오래 있으면", 80, "fg", 300, BOLD), T(1, "신경이 혈관을 조임", 96, "acc", 420)], cross),
    (NAVY, [T(0, "손끝 속 부피가 줄어서", 76, "fg", 300, BOLD), T(1, "겉 피부가 주름", 100, "acc", 420)], shrink),
    (DARK, [T(0, "증거?", 120, "sub", 680, BOLD), T(1, "1930년대부터 알려짐", 96, "fg", 840)], None),
    (TEAL, [T(0, "신경이 다친 손가락은", 76, "fg", 300, BOLD), T(1, "물에 담가도 매끈", 100, "acc", 420)], nerve_test),
    (DARK, [T(0, "그래서 병원에선", 104, "sub", 680, BOLD), T(1, "신경 검사에도 씀", 128, "fg", 840)], None),
    (ORG, [T(0, "쭈글쭈글은", 110, "fg", 680, BOLD), T(1, "몸이 일부러 만든 것", 112, "acc", 850)], None, {"final"}),
    (SKY, [T(0, "왜 그럴까?", 96, "fg", 300, BOLD), T(1, "젖은 물건 잘 잡게?", 96, "acc", 420)], grip),
    (DARK, [T(0, "다음엔 뭐 알려줄까?", 84, "fg", 780), T(2, "댓글로 신청", 100, "acc", 920)], None),
]
run_fast(S, "/home/claude/out/S15_물에오래있으면손가락쭈글_과학_빠른.mp4", "BIO · UNIT 15",
         foot="쭈글 = 신경이 혈관을 조여서, 신경 다친 손가락은 안 쭈글")
