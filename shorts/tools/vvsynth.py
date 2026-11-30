"""VOICEVOX 자연 발음 합성 (노트북 voice_gen12.ps1과 같은 방식, spm=0 경로).
사용: python3 vvsynth.py <out.wav> <kana> <hl>   (예: ダイガク 0111)
kana는 AquesTalk식 표기, '로 악센트 표시, 장음은 ー 대신 모음(ステ'エキ)."""
import json, sys, urllib.parse, urllib.request

E = "http://127.0.0.1:50021"
SPK = 47  # ナースロボ＿タイプＴ ノーマル


def _post(path, body=None):
    req = urllib.request.Request(E + path, data=body, method="POST",
                                 headers={"Content-Type": "application/json"} if body else {})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


BOOST = 0.15  # 높은 박 = 평균+0.15, 낮은 박 = 평균-0.15 (차이 0.30 ≈ 5반음). 정훈이 고른 '높낮이 강조' 버전.


def synth(out, kana, hl, post=0.2, boost=BOOST):
    q = json.loads(_post(f"/audio_query?speaker={SPK}&text=" + urllib.parse.quote("あ")))
    ap = json.loads(_post(f"/accent_phrases?speaker={SPK}&is_kana=true&text=" + urllib.parse.quote(kana)))
    q["accent_phrases"] = ap
    moras = [m for a in ap for m in a["moras"]]
    voiced = [m["pitch"] for m in moras if m["pitch"] > 0]
    base = sum(voiced) / max(1, len(voiced))
    for i, m in enumerate(moras):           # 화면 그래프(hl)대로 높낮이를 크게 준다
        if m["pitch"] > 0 and i < len(hl):
            m["pitch"] = base + (boost if hl[i] == "1" else -boost)
    q.update(prePhonemeLength=0.1, postPhonemeLength=post, outputSamplingRate=44100)
    wav = _post(f"/synthesis?speaker={SPK}", json.dumps(q).encode())
    open(out, "wb").write(wav)
    return len(moras)


def accent_of(word):
    """VOICEVOX 사전의 악센트 (검증용): [(accent, 'カナ')]"""
    ap = json.loads(_post(f"/accent_phrases?speaker={SPK}&text=" + urllib.parse.quote(word)))
    return [(a["accent"], "".join(m["text"] for m in a["moras"])) for a in ap]


if __name__ == "__main__":
    print(synth(sys.argv[1], sys.argv[2], sys.argv[3]))
