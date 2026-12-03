# 잠깐 과학 — 매일 1편 자동 제작 + 예약

매일 예약 작업이 이 문서를 따라 과학 쇼츠 1편을 만들고 YouTube(잠깐 과학 채널)에 예약 업로드한다.
정훈이 2026-12-03 "하루 1편 자동"으로 승인함.

## 0. 준비
1. 저장소 `kingganreal/Cllll` 의 `shorts` 브랜치를 받는다(push 권한, add_repo). 예: `/home/claude/cllll`.
2. `mkdir -p /home/claude/sv /home/claude/out && cp science/tools/* /home/claude/sv/` (이후 /home/claude/sv 에서 작업).
3. `pip install --break-system-packages -q numpy scipy pillow` 필요하면. 폰트는 Noto Sans CJK(/usr/share/fonts/opentype/noto/). 없으면 `apt-get install -y fonts-noto-cjk`.

## 1. 주제 고르기
- `science/topics_used.tsv` 에 있는 주제는 다시 쓰지 않는다(같은 원리 다른 제목도 피함).
- "왜 ~할까?" 일상 궁금증, 몸·빛·소리·전자기기·생활 물리. 첫 화면 한 줄로 궁금해지는 것.
  흔한 오개념을 뒤집는 반전이 있으면 우선.
- 의학 주제는 마지막에 "심하면 병원" 같은 안전 문구를 foot에.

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
5. 예약이 이미 7일 넘게 쌓여 있으면 그날은 만들지 않고 끝낸다(재고 과다 방지).

## 금지
- 정훈 목소리, 애니·남의 영상 클립, "R&E" 문구.
- 공개(public) 즉시 업로드 금지 — 항상 private + publish_at.
