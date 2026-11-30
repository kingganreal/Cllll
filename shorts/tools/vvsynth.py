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


def synth(out, kana, hl, post=0.2):
    q = json.loads(_post(f"/audio_query?speaker={SPK}&text=" + urllib.parse.quote("あ")))
    ap = json.loads(_post(f"/accent_phrases?speaker={SPK}&is_kana=true&text=" + urllib.parse.quote(kana)))
    q["accent_phrases"] = ap
    moras = [m for a in ap for m in a["moras"]]
    prev = -1
    for i, m in enumerate(moras):           # 화면 높낮이와 방향이 다르면 ±0.12로 보정
        if m["pitch"] <= 0:
            continue
        if prev >= 0 and i < len(hl):
            pp, cur = moras[prev]["pitch"], m["pitch"]
            if hl[prev] == "1" and hl[i] == "0" and cur > pp - 0.1:
                m["pitch"] = pp - 0.12
            if hl[prev] == "0" and hl[i] == "1" and cur < pp + 0.1:
                m["pitch"] = pp + 0.12
        prev = i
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
