"""퀴즈 포맷 Q: '일본어로 뭐라고 해?' — python3 gen_q.py ep/q01.json"""
import json, sys, urllib.parse
from PIL import Image, ImageDraw
from beatlib import *
from vvsynth import _post, SPK
cfg = json.load(open(sys.argv[1])); EP = cfg["id"]; WORDS = cfg["words"]
N = len(WORDS); PER = 3; NB = PER * N + 1; TOTAL = NB * BAR
def tts(name, w):
    if w.get("kana"):
        q = json.loads(_post(f"/audio_query?speaker={SPK}&text=" + urllib.parse.quote("あ")))
        q["accent_phrases"] = json.loads(_post(f"/accent_phrases?speaker={SPK}&is_kana=true&text=" + urllib.parse.quote(w["kana"])))
    else:
        q = json.loads(_post(f"/audio_query?speaker={SPK}&text=" + urllib.parse.quote(w.get("say", w["kanji"]))))
    q.update(prePhonemeLength=0.1, postPhonemeLength=0.2, outputSamplingRate=44100)
    open(f"{VOX_DIR}/{name}.wav", "wb").write(_post(f"/synthesis?speaker={SPK}", json.dumps(q).encode()))
for i, w in enumerate(WORDS): tts(f"{EP}_{i}", w)
tts(f"{EP}_mx", {"kanji": "メリークリスマス"})
import random as _r
_R = _r.Random(25)
SNOW = [(_R.uniform(0, W), _R.uniform(0, H), _R.uniform(40, 110), _R.uniform(4, 11), _R.uniform(0, 6.28)) for _ in range(80)]
GRN = (28, 70, 46); ORN = (255, 122, 0)
def snow(d, t, bg):
    for x0, y0, sp, r, ph in SNOW:
        y = (y0 + sp * t) % (H + 40) - 20; x = x0 + 18 * math.sin(t * 1.3 + ph)
        d.ellipse((x - r, y - r, x + r, y + r), fill=mixc(WHITE, 0.30 if r < 8 else 0.45, bg))
def tree(d, cx, base, s, bg, t):
    for k in range(3):
        w = (220 - 50 * k) * s; top = base - (150 + 110 * k) * s; bot = base - 110 * k * s
        d.polygon([(cx - w / 2, bot), (cx + w / 2, bot), (cx, top)], fill=GRN)
    d.rectangle((cx - 16 * s, base, cx + 16 * s, base + 40 * s), fill=(60, 40, 30))
    st = base - 400 * s; r = 26 * s * (1 + 0.15 * max(0.0, 1 - (t % BAR) / 0.3))
    pts = [(cx + (r if i % 2 == 0 else r * 0.45) * math.cos(-math.pi / 2 + i * math.pi / 5), st + (r if i % 2 == 0 else r * 0.45) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]
    d.polygon(pts, fill=ACC)
    for j, (ox, oy) in enumerate(((-50, -70), (40, -40), (-20, -170), (30, -250), (-35, -290))):
        d.ellipse((cx + ox * s - 9 * s, base + oy * s - 9 * s, cx + ox * s + 9 * s, base + oy * s + 9 * s), fill=ORN if j % 2 else ACC)
def decor(d, t, bg):
    snow(d, t, bg)
    d.ellipse((-200, 1820, W + 200, 2200), fill=mixc(WHITE, 0.16, bg))
    tree(d, 150, 1820, 0.62, bg, t); tree(d, W - 160, 1840, 0.5, bg, t)
def header(d):
    ctext(d, 190, "일본어로 뭐라고 해?", F(BOLD, 58), GRAY)
    ctext(d, 270, cfg["theme"], F(BLACK, 96), WHITE)
def frame(t):
    bar = int(t / BAR); u = t - bar * BAR
    flash = max(0.0, 1 - u / 0.3) * 0.05 if 0 < bar < NB - 1 else 0
    bg = tuple(int(c + 255 * flash) for c in BG)
    im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
    decor(d, t, bg)
    ctext(d, 1600, "음성: VOICEVOX:ナースロボ＿タイプＴ", F(REG, 30), DIM, bg=bg)
    if False:
        ctext(d, 560, "일본어로", F(BLACK, 130), WHITE, bg=bg)
        ctext(d, 720, "뭐라고 해?", F(BLACK, 130), WHITE, bg=bg)
        ctext(d, 940, cfg["theme"], F(BLACK, 80), ACC, bg=bg)
        ctext(d, 1080, "3초 안에 맞혀봐", F(BOLD, 60), GRAY, bg=bg)
        return im
    if bar == NB - 1:
        ctext(d, 470, "メリークリスマス！", fit("メリークリスマス！", 96, idx=JP), ACC, pop_at(t, bt(bar, 0)), bg=bg)
        ctext(d, 600, "메리- 쿠리스마스", F(BOLD, 52), GRAY, pop_at(t, bt(bar, 0)), bg=bg)
        ctext(d, 760, "몇 개 맞혔어?", F(BLACK, 110), WHITE, pop_at(t, bt(bar, 1)), bg=bg)
        ctext(d, 920, f"댓글로 ?/{N}", F(BLACK, 90), ACC, pop_at(t, bt(bar, 2)), bg=bg)
        ctext(d, 1100, "저장해두고 복습", F(BOLD, 60), GRAY, pop_at(t, bt(bar, 3)), bg=bg)
        return im
    beat_bar(d, t, bg=bg)
    header(d)
    k = bar // PER; rev = bar % PER == PER - 1; w = WORDS[k]; s = PER * k
    ctext(d, 420, f"{k + 1} / {N}", F(BOLD, 44), DIM, bg=bg)
    ctext(d, 560, w["ko"], fit(w["ko"], 140), WHITE, pop_at(t, bt(s, 0)) if (not rev and k) else 1, bg=bg, lift=40)
    if not rev:
        for j, n in enumerate("321"):
            tb = bt(s, 2 + 2 * j)
            if tb <= t < tb + 2 * QB:
                hit = max(0.0, 1 - (t - tb) / 0.3)
                ctext(d, 840 - 20 * hit, n, F(BLACK, int(220 + 60 * hit)), ACC, pop_at(t, tb), bg=bg)
        return im
    a = pop_at(t, bt(s + PER - 1, 0)); hit = max(0.0, 1 - u / 0.25)
    ctext(d, 820 - 15 * hit, w["kana_show"], fit(w["kana_show"], int(150 + 20 * hit), idx=JP), ACC, a, bg=bg, lift=40)
    if w["kanji"] != w["kana_show"]: ctext(d, 1040, w["kanji"], fit(w["kanji"], 90, BOLD, idx=JP), WHITE, a, bg=bg)
    ctext(d, 1180, w["pr"], F(BOLD, 64), GRAY, pop_at(t, bt(s + PER - 1, 1)), bg=bg)
    if w.get("tip"): ctext(d, 1300, w["tip"], fit(w["tip"], 46, REG), GRAY, pop_at(t, bt(s + PER - 1, 2)), bg=bg)
    return im
mx = Mix(NB)
mx.music(full_from=1, drops={})
def bell(t0, amp=0.05):
    x = tt(0.12); sig = sum(np.sin(2 * np.pi * f * x) for f in (5200, 6900, 8300)) / 3
    n = np.diff(rng.standard_normal(len(x) + 1)) * 0.4
    mx.put(mx.mus, t0, (sig + n) * np.exp(-x * 45) * amp)
for bar_ in range(NB - 1):
    for e in range(8): bell(bt(bar_, e / 2), 0.06 if e % 2 else 0.035)
def chime(t0, m, amp=0.12):
    x = tt(0.9); f = note(m)
    mx.put(mx.mus, t0, (np.sin(2 * np.pi * f * x) + 0.4 * np.sin(2 * np.pi * 2.76 * f * x)) * np.exp(-x * 5) * amp)
for j, m in enumerate((84, 88, 91, 96)): chime(bt(NB - 1, j), m)
for k in range(N):
    s = PER * k
    mx.whoosh(bt(s, 0) - 0.3) if k else None
    mx.pop(bt(s, 0))
    for j in range(3): mx.blip(bt(s, 2 + 2 * j), high=(j == 2), amp=0.22)
    mx.voice(bt(s + PER - 1, 0), f"{EP}_{k}")
    mx.voice(bt(s + PER - 1, 2), f"{EP}_{k}")
mx.voice(bt(NB - 1, 0) + 0.05, f"{EP}_mx")
mx.pop(bt(NB - 1, 0))
mx.mus *= 0.6
wav = f"/tmp/{EP}.wav"; mx.write(wav)
if "--preview" in sys.argv:
    preview(frame, [0.5, bt(0, 4.5), bt(2, 0.6), bt(8, 0.6), bt(11, 0.6), bt(NB-1, 3.5)], f"/tmp/{EP}_p.png")
else:
    render(frame, TOTAL, wav, cfg["out"])
    print("ok", cfg["out"], TOTAL)
