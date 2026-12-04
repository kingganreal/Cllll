"""퀴즈 포맷 Q: '일본어로 뭐라고 해?' — python3 gen_q.py ep/q01.json"""
import json, sys, urllib.parse
from PIL import Image, ImageDraw
from beatlib import *
from vvsynth import _post, SPK
cfg = json.load(open(sys.argv[1])); EP = cfg["id"]; WORDS = cfg["words"]
N = len(WORDS); PER = 3; NB = 1 + PER * N + 1; TOTAL = NB * BAR
def tts(name, w):
    if w.get("kana"):
        q = json.loads(_post(f"/audio_query?speaker={SPK}&text=" + urllib.parse.quote("あ")))
        q["accent_phrases"] = json.loads(_post(f"/accent_phrases?speaker={SPK}&is_kana=true&text=" + urllib.parse.quote(w["kana"])))
    else:
        q = json.loads(_post(f"/audio_query?speaker={SPK}&text=" + urllib.parse.quote(w.get("say", w["kanji"]))))
    q.update(prePhonemeLength=0.1, postPhonemeLength=0.2, outputSamplingRate=44100)
    open(f"{VOX_DIR}/{name}.wav", "wb").write(_post(f"/synthesis?speaker={SPK}", json.dumps(q).encode()))
for i, w in enumerate(WORDS): tts(f"{EP}_{i}", w)
def header(d):
    ctext(d, 190, "일본어로 뭐라고 해?", F(BOLD, 58), GRAY)
    ctext(d, 270, cfg["theme"], F(BLACK, 96), WHITE)
def frame(t):
    bar = int(t / BAR); u = t - bar * BAR
    flash = max(0.0, 1 - u / 0.3) * 0.05 if 0 < bar < NB - 1 else 0
    bg = tuple(int(c + 255 * flash) for c in BG)
    im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
    ctext(d, 1600, "음성: VOICEVOX:ナースロボ＿タイプＴ", F(REG, 30), DIM, bg=bg)
    if bar == 0:
        ctext(d, 560, "일본어로", F(BLACK, 130), WHITE, bg=bg)
        ctext(d, 720, "뭐라고 해?", F(BLACK, 130), WHITE, bg=bg)
        ctext(d, 940, cfg["theme"], F(BLACK, 80), ACC, bg=bg)
        ctext(d, 1080, "3초 안에 맞혀봐", F(BOLD, 60), GRAY, bg=bg)
        return im
    if bar == NB - 1:
        ctext(d, 640, "몇 개 맞혔어?", F(BLACK, 110), WHITE, pop_at(t, bt(bar, 0)), bg=bg)
        ctext(d, 800, f"댓글로 ?/{N}", F(BLACK, 90), ACC, pop_at(t, bt(bar, 1)), bg=bg)
        ctext(d, 1000, "저장해두고 복습", F(BOLD, 60), GRAY, pop_at(t, bt(bar, 2)), bg=bg)
        return im
    beat_bar(d, t, bg=bg)
    header(d)
    k = (bar - 1) // PER; rev = (bar - 1) % PER == PER - 1; w = WORDS[k]; s = 1 + PER * k
    ctext(d, 420, f"{k + 1} / {N}", F(BOLD, 44), DIM, bg=bg)
    ctext(d, 560, w["ko"], fit(w["ko"], 140), WHITE, pop_at(t, bt(s, 0)) if not rev else 1, bg=bg, lift=40)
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
for k in range(N):
    s = 1 + PER * k
    mx.whoosh(bt(s, 0) - 0.3) if k else None
    mx.pop(bt(s, 0))
    for j in range(3): mx.blip(bt(s, 2 + 2 * j), high=(j == 2), amp=0.22)
    mx.voice(bt(s + PER - 1, 0), f"{EP}_{k}")
    mx.voice(bt(s + PER - 1, 2), f"{EP}_{k}")
mx.pop(bt(NB - 1, 0))
wav = f"/tmp/{EP}.wav"; mx.write(wav)
if "--preview" in sys.argv:
    preview(frame, [0.5, bt(1, 2.5), bt(1, 4.5), bt(1, 6.5), bt(3, 0.4), bt(3, 3)], f"/tmp/{EP}_p.png")
else:
    render(frame, TOTAL, wav, cfg["out"])
    print("ok", cfg["out"], TOTAL)
