"""C 에피소드 JSON(들)로 목소리 합성 + 영상 렌더링.
사용: python3 make_daily.py ep/c33.json ep/c34.json
JSON의 a/b에는 gen_c5 필드(pr, mean, mora, tag?) + "kana"(VOICEVOX 악센트 표기, 평판은 끝에 ')가 있어야 함.
VOICEVOX 엔진이 127.0.0.1:50021에서 돌고 있어야 한다."""
import json, os, subprocess, sys
from vvsynth import synth

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(HERE, "vox"), exist_ok=True)
for path in sys.argv[1:]:
    cfg = json.load(open(path))
    ep = os.path.basename(cfg["out"])[:3].lower()
    for k in ("a", "b"):
        w = cfg[k]
        hl = "".join(str(m[1]) for m in w["mora"])
        n = synth(os.path.join(HERE, "vox", f"{ep}{k}_f.wav"), w["kana"], hl)
        if n != len(w["mora"]):
            sys.exit(f"{ep}{k}: VOICEVOX 모라 수 {n} != 화면 모라 수 {len(w['mora'])} ({w['kana']})")
    r = subprocess.run([sys.executable, os.path.join(HERE, "gen_c5.py"), path], cwd=HERE, capture_output=True, text=True)
    print(ep, r.stdout.strip()[-80:], r.stderr.strip()[-300:])
