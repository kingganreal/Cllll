# 잠깐 과학 — 매일 1편 자동 제작 + 예약

매일 예약 작업이 이 문서를 따라 과학 쇼츠 1편을 만들고 YouTube(잠깐 과학 채널)에 예약 업로드한다.
정훈이 2026-12-03 "하루 1편 자동"으로 승인함.

## 0. 준비
1. 저장소 `kingganreal/Cllll` 의 `shorts` 브랜치를 받는다(push 권한, add_repo). 예: `/home/claude/cllll`.
2. `mkdir -p /home/claude/sv /home/claude/out && cp science/tools/* /home/claude/sv/` (이후 /home/claude/sv 에서 작업).
3. `pip install --break-system-packages -q numpy scipy pillow` 필요하면. 폰트는 Noto Sans CJK(/usr/share/fonts/opentype/noto/). 없으면 `apt-get install -y fonts-noto-cjk`.

## 1. 주제 고르기 (가장 중요 — 정훈 요청 2026-12-03)
- `science/topics_used.tsv` 에 있는 주제는 다시 쓰지 않는다.
- **정훈이 원하는 결:** "팔꿈치 박으면 왜 전기가 찌릿?", "급소 맞으면 왜 배까지 아파?" 처럼
  **누구나 몸으로 겪어봤는데 이유는 모르는 것**, 듣자마자 "아 맞아 그거 왜 그래?" 하게 되는 것.
  살짝 웃기거나 민망한 것도 좋음.
- **피할 것:** 교과서 단골(하늘이 파란 이유, 무지개, 전자레인지, 엘리베이터 같은 기계 원리),
  "~는 어떻게 작동할까" 식의 설명형, 이미 다 아는 상식.
- 후보 예시(쓰기 전 반드시 사실 검증, 근거가 약하거나 학계 논쟁 중이면 버림):
  다리 저릴 때 찌릿찌릿한 이유 / 아이스크림 먹으면 머리 띵(브레인 프리즈) / 손가락 꺾으면 뚝 소리 /
  잠들 때 몸이 툭 떨어지는 느낌(입면 경련) / 녹음한 내 목소리가 낯선 이유(골전도) /
  눈 세게 감으면 보이는 빛(안내섬광) / 햇빛 보면 재채기 나는 사람 / 물에 오래 있으면 손가락 쭈글(신경 반응) /
  자기가 간지럼 태우면 안 간지러운 이유 / 민트 먹고 물 마시면 차가운 이유(TRPM8) /
  매운 거 먹으면 아프고 땀나는 이유(TRPV1) / 머리 부딪히면 별 보이는 이유 / 비행기에서 귀 먹먹 /
  겨울에 문고리 정전기 / 소름은 왜 돋을까 / 양파 썰면 눈물 / 배에서 꼬르륵
- 하루 하나. 몸·감각 주제 위주로 하되, 3편 연속 같은 부위는 피한다.
- 의학 주제는 foot에 "심하면 병원" 류 안전 문구.

## 2. 사실 검증 (1순위)
- WebSearch로 핵심 사실·수치를 2곳 이상에서 확인. 수치는 직접 계산해 맞춰본다.
- 확신 없는 주장은 빼거나 주제를 바꾼다.

## 3. 대본 → 영상 (빠른 템포 run_fast 필수)
- `sci10f.py`, `sci11f.py`, `sci2f.py` 를 예시로 `sciNN.py` 작성(NN = topics_used 마지막 S번호 + 1).
- 장면 S = [(팔레트, [T(박, 글자, 크기, 색키, y)], 그림함수 또는 None, ...)] — 예시 파일 형식 그대로.
- run_fast 규칙: 글자만 있는 장면은 2박, 그림 장면은 4박. 첫 장면은 0프레임에 질문이 다 보여야 함(첫 3초 이탈 방지).
- 길이 13~25초. 장면 8~12개. 흐름: 질문 → 흔한 생각 → 진짜 이유(그림) → 핵심 한 방 → 반전/확장 → 결론 → "다음엔 뭐 알려줄까?".
- 그림은 PIL로 직접. 남의 이미지·캐릭터 금지. 하단 1/4(y>1450)엔 중요한 것 두지 않기.
- 출력: `run_fast(S, "/home/claude/out/SNN_<제목>_과학_빠른.mp4", "<분야> · UNIT NN", foot="...")`.
- 확인: `ffmpeg -i out.mp4 -vf "select='eq(n\,0)+eq(n\,90)+eq(n\,240)+eq(n\,360)',scale=270:480,tile=4x1" -frames:v 1 p.png` 를 Read로 직접 보고 겹침·잘림·오타 확인. 문제 있으면 고쳐서 다시.

## 4. 업로드
1. 영상과 `sciNN.py` 를 `science/` 와 `science/tools/` 에 넣고 commit + `git -c push.negotiate=true push origin shorts`.
2. raw URL(`https://raw.githubusercontent.com/kingganreal/Cllll/shorts/science/<URL인코딩 파일명>`)이 200인지 curl로 확인.
3. Windsor `execute_action`: connector `youtube`, account `134569`, action `upload_video`, params:
   video_url, title("…? #shorts", 100자 이하), description(한두 줄 설명 + "#과학 #잠깐과학 #shorts"),
   tags, made_for_kids false, privacy_status "private", publish_at = topics_used 마지막 날짜 다음날 "YYYY-MM-DDT19:00:00+09:00", category_id "27".
4. topics_used.tsv 에 한 줄 추가(번호, 주제, video_id, 공개 시각) → commit + push.

## 금지
- 정훈 목소리, 애니·남의 영상 클립, "R&E" 문구.
- 공개(public) 즉시 업로드 금지 — 항상 private + publish_at.
