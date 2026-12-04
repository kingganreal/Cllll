# 한끝 일본어 — 매일 C 1편 + 퀴즈 Q 1편 자동 제작

매일 밤 9시(KST) 예약 작업이 이 문서를 따라 **C 1편(낮 12:00 슬롯) + 퀴즈 Q 1편(저녁 20:00 슬롯)** 을 만들고 Metricool에 예약한다. (2026-12-04 정훈 결정: 저녁은 퀴즈, C와 Q 개수를 같게)
사용자(정훈)가 클라우드 작업 공간에서 **공식 VOICEVOX 엔진(github.com/VOICEVOX/voicevox_engine 릴리스) 실행을 명시적으로 허락함 (2026-11-30)**.

## 0. 준비 (매 실행마다 새 세션)
1. 이 저장소 `kingganreal/cllll`의 `shorts` 브랜치를 받는다(push 권한 필요, add_repo). 작업 폴더 예: `/home/claude/cllll`.
2. `cp -r shorts/tools /home/claude/sv` (도구 폴더. 이후 명령은 /home/claude/sv 에서).
3. VOICEVOX 엔진 0.26.2 (사용자 노트북 앱과 같은 버전, 출력이 완전히 같음을 확인함):
   ```
   mkdir -p /tmp/vv && cd /tmp/vv
   curl -sL -o e.7z https://github.com/VOICEVOX/voicevox_engine/releases/download/0.26.2/voicevox_engine-linux-cpu-x64-0.26.2.7z.001
   pip install --break-system-packages -q py7zr && python3 -c "import py7zr;py7zr.SevenZipFile('e.7z').extractall('.')"
   cd linux-cpu-x64 && chmod +x run && ./run --host 127.0.0.1 --port 50021   # 백그라운드로
   ```
   `curl -s http://127.0.0.1:50021/version` 이 "0.26.2" 를 주면 준비 완료.
   엔진 실행이 막히면 그날은 만들지 말고 4번의 알림만 남긴다(목소리 없는 영상 금지).

## 목소리 높낮이
`vvsynth.py`가 화면 그래프(hl)대로 높은 박=평균+0.15, 낮은 박=평균-0.15로 강조한다(2026-11-30 정훈이 고른 방식). 이 값을 줄이지 말 것.

## 1. C 소재 1개 고르기
- `shorts/pairs_used.tsv` 에 있는 짝은 절대 다시 쓰지 않는다(뜻 하나만 겹쳐도 피함).
- 종류: 장음, 촉음, 요음, 청음/탁음, 높낮이. 전날과 다른 종류로.
- 뜻 차이가 웃긴 짝, 일상·애니에서 흔한 단어 우선. 성적인 뜻이 있는 짝도 써도 됨(2026-12-03 정훈이 제한 없앰).
- 높낮이 짝이 단독으로 같게 들리면(평판 vs 미고형) 조사(が/だ)를 붙여 차이를 보이게(C29 はなが, C31 すきだ 참고).

## 2. 일본어 검증 (교육 채널 — 틀리면 끝)
- 각 단어의 도쿄 표준어 악센트를 웹에서 확인(mojimori.app/words/<romaji> 등) + VOICEVOX 사전과 비교:
  `python3 -c "from vvsynth import accent_of; print(accent_of('咳'))"` (평판어는 accent=모라 수로 나옴).
  둘이 다르면 웹 사전을 따르고, 확신이 없으면 그 짝을 버리고 다른 짝을 고른다.
- 한글 발음 표기: 장음은 '-' (스테-키), 촉음은 받침(캇타), 요음은 한 글자(쿄-).

## 3. JSON 작성 → 제작
`ep/cNN.json` (NN = pairs_used.tsv 마지막 번호 + 1, + 2). 형식은 `ep/c17.json`~`c32.json` 참고, a/b에 `kana` 추가:
- mora = [글자, 높음1/낮음0, 강조1/0]. 달라지는 모라만 강조(노랑).
- 같은 박 수·같은 높낮이 짝은 `tag`(예: "탁음 だ"/"청음 た", "내려감"/"올라감").
- kana: VOICEVOX 표기. 악센트 위치에 `'`, **평판어는 끝에 `'`**(ダイガク'), 장음은 ー 대신 모음(ステ'エキ, カ'アド).
- hook 2줄, punch 2쌍. 반전 공식: 구체적인 상황 하나 → 한 끝 차이로 망하기. "→ 큰일 남" 같은 뜻 바꿔 말하기 금지. 첫 줄 = 맞는 버전, 둘째 줄 = 틀린 버전.
- out: `/mnt/user-data/outputs/CNN_<첫단어 한글>_같은발음다른뜻.mp4`
```
cd /home/claude/sv && python3 make_daily.py ep/cNN.json
```
- 만든 뒤 `CNN_...mp4.png` 미리보기 타일을 직접 열어 글자 넘침·겹침·오타 확인. 문제 있으면 고쳐서 다시.

## 영상 형식 (2026-12-02부터 gen_c6, 7마디 13초)
첫 프레임부터 훅 문장 전체가 떠 있고 틀린 쪽 발음을 바로 들려준다 → 단어A 1마디 → 단어B 1마디 → 비교 1마디 → 반전 2마디 → 아웃트로 1마디. 인스타 첫 3초 이탈률 64%가 나와서 바꾼 것. make_daily.py가 gen_c6.py를 부른다.

## 4. 올리기 + 예약
1. `cp` 영상 → 저장소 `shorts/CNN.mp4`, json → `shorts/tools/ep/`, pairs_used.tsv에 줄 추가, commit + push (shorts 브랜치).
2. Metricool(blogId 8435717, Asia/Seoul) `getScheduledPosts` 로 앞으로 예약된 youtube 글을 보고, C는 **첫 빈 12:00 슬롯**, Q는 **첫 빈 20:00 슬롯**에 넣는다(지금 예약이 한 달 넘게 쌓여 있으니 맨 뒤에 붙는 게 정상). draft인 글은 무시.
3. `createScheduledPost`: media = `https://raw.githubusercontent.com/kingganreal/cllll/shorts/shorts/CNN.mp4`, providers youtube + instagram(instagramData {type:"REEL", showReelOnFeed:true, isAiGenerated:false}),
   youtubeData {title, type:"short", privacy:"public", tags, category:"EDUCATION", madeForKids:false, isAiGeneratedContent:false}.
   text = 제목 + `\n다음에 뭐 알려줄까? 댓글로 신청 ↓\n※ 악센트는 표준어(도쿄) 기준\n음성: VOICEVOX:ナースロボ＿タイプＴ\n` + 해시태그(tags 앞에 #).
   **VOICEVOX 크레딧 필수.** 태그 예: 일본어, 일본어발음(또는 일본어악센트), 애니일본어, 일본어공부, shorts (+상황 맞으면 일본여행).
   제목: 반전 상황을 짧게("열쇠 찾다가 감 사러 간 사람").
4. 응답의 media가 static.metricool.com 으로 바뀌었는지 확인.

## Q 퀴즈 "일본어로 뭐라고 해?" (저녁 20:00)
- 도구: `gen_q.py ep/qNN.json` (NN = `shorts/quiz_used.tsv` 마지막 번호 + 1). 형식은 `ep/q04.json` 참고.
  (인트로 없음, 첫 단어가 0초부터 보임) 단어마다 3마디(한국어 단어 → 3·2·1 카운트다운 2박씩 → 히라가나/한자/한글발음 공개, 음성 2번) → 아웃트로("몇 개 맞혔어? 댓글로 ?/7", "저장해두고 복습"). 단어 7개, 41초.
- 테마는 quiz_used.tsv 에 없는 것으로(같은 테마 ②편은 단어가 안 겹치면 OK). 단어 7개는 초급~중급 일상어.
- words: {"ko","kana_show"(히라가나, 외래어는 가타카나),"kanji"(한자 또는 kana와 같음),"pr"(한글 발음, 장음 '-')}.
  음성은 kanji로 합성. 먼저 `audio_query`의 모라 읽기가 kana_show와 같은지 확인하고(VOICEVOX는 エイ→エエ, ウ→オ 로 씀 — 그건 정상), 읽기가 틀리면 그 단어에 `"say": "<히라가나>"` 추가.
  악센트를 직접 지정하려면 `"kana": "アサ'ッテ"` (평판어는 끝에 ').
- 미리보기: `python3 gen_q.py ep/qNN.json --preview` → /tmp/qNN_p.png 확인.
- 올리기: 영상 → `shorts/quiz2/QNN_일본어로뭐라고해_<테마>.mp4`, json → shorts/tools/ep/, quiz_used.tsv 줄 추가, push.
  createScheduledPost: 제목 `일본어로 뭐라고 해? <테마> | 3초 퀴즈`, text = 제목 + `\n몇 개 맞혔어? 댓글로 ?/7\n저장해두고 복습하기\n음성: VOICEVOX:ナースロボ＿タイプＴ\n#일본어 #일본어단어 #일본어퀴즈 #일본어공부 #shorts`, tags [일본어, 일본어단어, 일본어퀴즈, 일본어공부, shorts], 나머지(providers·instagramData·youtubeData)는 C와 같음.

## 절대 규칙
애니 클립·캐릭터 그림 금지, 정훈 목소리 금지, 크레딧 필수, 중복 짝 금지, 틀린 악센트로 올리느니 안 올림.
