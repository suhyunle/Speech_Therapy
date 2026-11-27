# 말랑말랑 (ship and giggle)

**자기 말소리를 눈으로 보며** 자음·모음 발음을 연습하는 서비스.
디자인 캔버스 「말랑말랑 — 발음 연습 앱」(보드 87개)을 기준으로 만든 Full-stack 구현이다.
말하면 정답과 비교해 **들린 그대로** 보여주고, 점수 대신 실제로 잰 값(크기·높이·바람 소리·모음 위치·글자 길이)만 보여준다.

![랜딩](docs/images/landing.jpg)

## 화면

| 오늘의 학습 | 소리 레슨 | 따라 말하기 (모음 지도) | 결과 |
|:---:|:---:|:---:|:---:|
| <img src="docs/images/home.jpg" width="200"> | <img src="docs/images/learn.jpg" width="200"> | <img src="docs/images/practice-vowel.jpg" width="200"> | <img src="docs/images/result.jpg" width="200"> |
| **발성 · 억양** | **ㅅ 쉬익 미터** | **모음 입모양** | **내 글로 연습 결과** |
| <img src="docs/images/voice.jpg" width="200"> | <img src="docs/images/smeter.jpg" width="200"> | <img src="docs/images/soundmap-vowels.jpg" width="200"> | <img src="docs/images/script-result.jpg" width="200"> |

넓은 화면에서는 왼쪽 메뉴와 대시보드형 배치로 바뀐다.

![웹 홈](docs/images/desktop-home.jpg)
![웹 결과](docs/images/desktop-result.jpg)

> 화면의 녹음·분석 결과는 실제로 녹음해서 분석한 값이다 (테스트 계정).

## 구조

```
Speech_Therapy/
├── frontend/        Next.js 14 · React · TypeScript · Tailwind · React Query · Zustand
├── backend/         NestJS 10 · Prisma 7 · PostgreSQL · JWT · Swagger
├── analyzer/        Python 분석 워커 · 한국어 음성 인식(sherpa-onnx) · Praat 측정 · 표준발음법 엔진
│   ├── phonetic/      새 음소 인식 엔진 (모델 Adapter · 정규화 · 정렬 · 합의)
│   ├── phonetic_api/  엔진 내부 API (FastAPI)
│   └── bench/         모델 비교 시험 도구
├── database/        마이그레이션 SQL 생성기
├── docs/            requirements · architecture · database-erd · api-specification · frontend/backend-structure · deployment
├── infrastructure/  dev-up.sh (Docker 없이 실행)
├── models/          (내려받는 음성 인식 모델, git 제외)
└── docker-compose.yml
```

## 🧩 통합 브랜치 `feat/malang-unified` — 디자인 흐름 + 입·혀 애니메이션 + 음소 엔진

`feat/phonetic-engine` 위에 세 가지를 한데 묶었다.

| | 무엇 | 어디 |
|---|---|---|
| **소리 엔진이 주** | 녹음 → 결과 흐름이 새 음소 엔진을 쓴다. 인식은 목표 없이 먼저, 그다음 비교. 모델끼리 갈리면 ‘확실 X’ | `analyzer/phonetic/bridge.py`, `malang_analyzer/pipeline.py`, 결과 화면 `PhoneticPanel` |
| **입모양·혀모양** | ‘말소리 거울’ 프로토타입의 움직이는 옆 단면도(혀·턱·입술·바람·목 떨림) + 거울 입모양 + 단계 칩을 소리 배우기 화면에 넣음. 자음 19개·모음 모두 | `frontend/src/features/articulation/` |
| **흐름은 디자인(zip) 그대로, 덜어낼 것은 숨김** | 핵심 한 바퀴(진단 → 배우기 → 녹음 → 결과 → 기록)만 보이게 | `frontend/src/config/features.ts` |

<img src="docs/images/learn-articulation.jpg" width="420">

**엔진을 쓰는 방식 (`PHONETIC_ENGINE`)** — `auto`(기본): ZIPA·slplab 이 그 녹음에 응답했으면 그 결과가 ‘들린 대로’와 통과 여부를 정하고(`primary`), 아니면 기존 판정을 두고 엔진 결과는 참고 칸으로만 보여 준다(`shadow`). Allosaurus 만으로는 정상 발음도 많이 다르게 들어서 주로 쓰지 않는다. `primary`·`shadow`·`off` 로 고정할 수 있다. 기존 받아쓰기 결과는 `result.legacy` 에 남는다.

**숨긴 것** (화면·코드는 그대로, `features.ts` 에서 `true` 또는 `NEXT_PUBLIC_FEATURES=all`): 내 글로 연습 · 발성/억양/길이 모음 화면 · 일주일 체크 · 내 목소리에 맞추기 · 연구 모드.
**남긴 것**: 튜토리얼 · 진단 · 학습 경로 · 소리 지도 · 모음 입모양 · 쉬익 미터 · 녹음/결과/확실하지 않음 · 내 녹음/성장 기록 · 복습 · 사람 귀 확인(엔진 검증 자료) · 하루 1분 발성 준비 · 실험실.

**확인한 것 / 못 한 것** — 애니메이션은 소리 배우기 화면에서 실제로 띄워 확인. 엔진 연결은 테스트(104개)와 실제 음성으로 파이프라인 실행까지. **ZIPA 가 주가 되는 경로는 가짜 모델로만 확인**(개발 환경에서 가중치를 받을 수 없음). 결과 화면은 타입 검사만 — DB·NestJS 를 띄우지 못해 화면으로 보지 못했다. 혀 위치의 해부학적 정확성은 언어재활사 검토가 필요하다.

점검 기록(빠진 것·접근성·보안, 고친 것 17가지와 남긴 것): [`docs/audit-2026-11-27.md`](docs/audit-2026-11-27.md)

## 🔬 발음 엔진 실험실 — 새 음소 인식 엔진 (브랜치 `feat/phonetic-engine`)

> 사용자가 **어떤 단어를 말하려 했는지가 아니라, 실제로 어떤 소리를 냈는지** 그대로 꺼내는 엔진.
> 설계: [`PLAN.md`](PLAN.md) · 사용법·시험 결과 자세히: [`docs/phonetic-engine.md`](docs/phonetic-engine.md)

| 시작 | 결과 (목표 단어 있음) | 인식만 (목표 없음) |
|:---:|:---:|:---:|
| <img src="docs/images/lab-start.jpg" width="220"> | <img src="docs/images/lab-result.jpg" width="220"> | <img src="docs/images/lab-recognize.jpg" width="220"> |

<img src="docs/images/lab-desktop.jpg" width="720">

### 가장 빠르게: 내 목소리로 바로 (Docker·로그인 없음)
```bash
git clone https://github.com/suhyunle/Speech_Therapy && cd Speech_Therapy && git checkout feat/phonetic-engine
cd analyzer && python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-lab.txt
python -m phonetic.lab          # 모델 받기(처음 한 번) → http://localhost:8001
# 기본은 이 PC 에서만 열린다(로그인이 없어서). 휴대폰: python -m phonetic.lab --https  → https://<PC IP>:8443 (믿을 수 있는 와이파이에서만)
# 모델이 실제 가중치로 도는지: python -m phonetic.lab --check
```
첫 시험은 목표 단어 없이 **가방 · 까방 · 카방**을 하나씩 녹음 → 모델별 첫소리(ㄱ·ㄲ·ㅋ)와 원본 기호를 표로 비교. 자세한 순서와 확인 범위는 [`docs/phonetic-engine.md`](docs/phonetic-engine.md).

### 앱 전체로 써 보기 (Docker)
가장 쉬운 방법: `sh scripts/dev-up.sh` — `.env` 를 만들어 비밀값을 채우고 전체를 띄운다. 로그인·로그인 없이 시작 모두 **API 서버가 떠 있어야** 동작한다 (`npm run dev` 만으로는 랜딩페이지만 보인다).

```bash
git clone https://github.com/suhyunle/Speech_Therapy && cd Speech_Therapy
git checkout feat/phonetic-engine
cp .env.example .env                       # POSTGRES_PASSWORD · JWT_SECRET · RECORDING_KEY 채우기 (docs/deployment.md)
docker compose --env-file .env up --build  # 처음엔 이미지 빌드 + ZIPA 모델 내려받기로 시간이 걸림
```
1. 브라우저에서 **http://localhost:3000** → 로그인 (또는 *로그인 없이 진단만 먼저 해보기*)
2. **설정 → 발음 엔진 실험실** (`/lab`)
3. 목표 단어는 비워 두거나(인식만) 적고(비교까지), **녹음하기** 또는 **녹음 파일 올리기**(wav·m4a·webm)

> 휴대폰으로 쓰려면 PC와 같은 와이파이에서 `http://<PC의 IP>:3000`. 많은 브라우저가 마이크를 **https 또는 localhost** 에서만 켜 주므로, 휴대폰에서는 파일 올리기가 더 쉽다.

### 화면에서 보이는 것
| 부분 | 뜻 |
|---|---|
| **모델 합의** | 목표 소리마다 모든 모델이 같다(초록) / 모두 다르다(빨강, `→ 들린 소리`) / 갈림(노랑 `?` = 확실하지 않음) |
| **큰 글자** | 모델이 들은 소리를 한글로 옮긴 추정값. 한글로 못 옮기는 소리는 `·` 나 자모로 남김(억지로 바꾸지 않음) |
| **원본** | 모델이 낸 기호 그대로 (IPA·자모·철자) — 후처리 전 |
| **음소 칩** | 노랑 = 모델 확률이 낮거나 후보끼리 비슷함, 점선 = 한국어 음소로 옮길 수 없음. 누르면 후보·시작 시간·확률 |
| **목표 비교** | 같음 · 괜찮음(표준 발음에서 허용되는 변이) · 바뀜 · 빠짐 · 더해짐 · 확실하지 않음 |

### 모델
| id | 출력 | 라이선스 | 기본 | 비고 |
|---|---|---|---|---|
| `zipa-cr-small` | IPA | CC BY 4.0 | ✅ (처음 시작할 때 받음) | PLAN 1순위 후보. **이 저장소에서는 아직 실측 전** |
| `slplab-ko` | 한글 자모 | **미표기** (실험 전용) | `WITH_HF_MODELS=1` | 한국어 음소 Wav2Vec2 |
| `w2v2-espeak` | IPA | Apache-2.0 | `WITH_HF_MODELS=1` | eSpeak 라벨 |
| `allosaurus-np` | IPA | GPL-3.0 | ✅ | 기존 numpy 포팅. 8kHz라 ㅅ 바람 소리를 못 봄 |
| `allosaurus` | IPA | GPL-3.0 | 설치 시 | 원본 패키지(torch) |
| `zipformer-ko` | 철자 | — | ✅ (기준선) | 받아쓰기 모델. 실제 단어 쪽으로 기움 → 비교용 |

```bash
WITH_HF_MODELS=1 docker compose --env-file .env up --build   # slplab·espeak 까지 (torch 포함, 이미지 큼)
PHONETIC_DEFAULT_MODELS=zipa-cr-small,zipformer-ko docker compose up   # 기본 모델 바꾸기
docker compose exec phonetic curl -s localhost:8001/api/models        # 모델 상태·쓸 수 없는 이유
```

### 엔진이 지키는 원칙 (테스트로 강제)
- 인식에 **목표 단어를 넣지 않는다** — `recognize` 에 목표를 보내면 400, 인식 층은 목표·표준발음 코드를 import 하지 않음 (`analyzer/tests/engine/test_principles.py`)
- 맞춤법·사전·문맥·LLM 보정 없음. 모델 **원본 출력은 그대로** 따로 돌려줌
- 애매한 소리를 정상/오류로 **강제 분류하지 않음** → `확실하지 않음` + 이유
- 녹음 상태가 나쁘거나 무음이면 **결과를 만들지 않음**
- 모델이 주지 않는 값(보정된 신뢰도 등)은 `null` + 이유

### 구조
```
녹음 ─▶ 전처리(16kHz, soxr, 음질 검사) ─▶ 모델 Adapter들(목표 없음) ─▶ 정규화(IPA/자모→한국어 음소, 한글 추정)
                                                                          │
                       목표 단어 ─▶ 표준 발음 + 허용 변이 ─▶ 정렬(조음 자질 비용) ─▶ 모델 합의 ─▶ 화면
```
| 위치 | 내용 |
|---|---|
| `analyzer/phonetic/` | 엔진 (`engine.py` 진입점, `recognizers/` 모델, `normalize/` 기호 체계, `target.py`, `align.py`) |
| `analyzer/phonetic_api/` | 내부 FastAPI (포트 8001, 밖에 열지 않음) |
| `backend/src/modules/phoneme/` | NestJS 프록시 (로그인 필요) |
| `frontend/src/app/lab/` | 실험실 화면 |
| `analyzer/bench/` | 모델 비교 도구 · 합성 시험 세트 · 결과 |

### API (`http://localhost:4000/api`, Bearer 토큰)
| 메서드 | 경로 | 입력 | 설명 |
|---|---|---|---|
| POST | `/phoneme/recognize` | `audio`, `models?`, `inventoryMode?` (`korean`·`full_ipa`), `topK?` | 목표 없이 인식. 모델별 `raw`(원본) · `normalized` |
| POST | `/phoneme/compare` | JSON `{phones, targetText}` | 이미 나온 음소 ↔ 목표 |
| POST | `/pronunciation/analyze` | `audio`, `targetText`, `models?` | 인식 → 비교 → `consensus` · `practiceRecommendations` |
| GET | `/phoneme/models` | | 모델 목록·라이선스·쓸 수 없는 이유 |
| GET | `/phoneme/health` | | 상태·지연 |

### 시험해 본 결과 (요약)
합성 음성 190개(목표 단어 + 일부러 틀린 발음, 잡음 3단계)로 쓸 수 있는 모델 3개를 비교했다. **합성음은 실제 청각장애인 발화가 아니므로 모델·설계를 서로 비교하는 데만 의미가 있다.**
- 받침 생략은 세 모델 모두 100% 잡음. **된소리 구분이 가장 약함** (ㄲ→ㄱ)
- 기준선 Zipformer 가 비단어를 실제 단어로 바꿔 적음: 우탄→"우산", 카방→"가방", 김티→"김치"
- 모델 하나로는 정상인데 오류로 보는 비율이 약 35% → **두 모델 합의로 20%** (감지율 69%→65%). 그래서 합의를 기본 출력으로 씀
- 표 전체·혼동표·불확실 기준값 실험: [`docs/phonetic-engine.md`](docs/phonetic-engine.md)

### 내 녹음으로 같은 시험 돌리기
```bash
# 폴더 안: wav 파일들 + manifest.json  [{"file":"a.wav","target":"사과","spoken":"타과","type":"consonant_sub","truthJamo":"ㅌㅏㄱㅘ"}]
# truthJamo = 사람이 들은 대로 적은 정답 (목표 단어가 아님)
docker compose cp ./my_set phonetic:/data/my_set   # 녹음 폴더를 컨테이너 안으로
docker compose exec phonetic python -m bench.run_bench /data/my_set --models zipa-cr-small,allosaurus-np,zipformer-ko --snr clean,20,10 --out /tmp/report.json
```

### 아직 안 된 것
- ZIPA·slplab 실측 (개발 환경에서 Hugging Face 접속이 막혀 연결부만 가짜 모델로 확인)
- 사람이 녹음·전사한 시험 세트 (PLAN §8.1) — 지금 수치는 합성음 기준
- 기존 학습 흐름(/attempts 결과 화면)에 새 엔진 연결 (Phase 6) — 지금은 실험실에서만
- `docker compose` 전체 빌드는 개발 환경에서 돌려 보지 못함 (Docker 데몬 없음). 화면·API·엔진은 직접 띄워서 확인

## 실행
```bash
cp .env.example .env    # 값 채우기 (docs/deployment.md)
docker compose --env-file .env up --build
# 웹 http://localhost:3000 · API http://localhost:4000/api · Swagger http://localhost:4000/api/docs
```

## 테스트
```bash
cd analyzer && ASR_MODEL_DIR=../models/sherpa-onnx-zipformer-korean-2024-06-24 .venv/bin/python -m pytest -q   # 기존 52 + 음소 엔진 44 (모델·torch 없으면 일부 건너뜀)
cd backend && npx jest && npm run test:e2e                                                                       # 단위 17 · 통합 32
cd frontend && npx vitest run                                                                                    # 9개
```

## 동작하는 것 (실제 DB·실제 분석으로 확인)
- **첫 실행**: 랜딩(출시 소식 신청) · 스플래시·환영 · 튜토리얼 6단계(‘아——’ 녹음을 기기에 두었다가 가입 뒤 기준 목소리로 이어씀) · 약관·개인정보
- **계정**: 아이디 가입·로그인(5회 잠금)·토큰 회전·게스트로 진단 후 가입 시 기록 이어받기 · 14세 미만 보호자 동의 · 비밀번호 바꾸기 · 간편 로그인 연결 · **이메일 인증 → 이메일로 비밀번호 재설정**(30분·한 번만, 계정이 있는지 알려주지 않음, 바꾸면 다른 기기 로그아웃 — 로컬 SMTP 서버로 실제 메일 왕복 확인)
- **시작**: 마이크 권한·거부 안내(웹은 QR로 휴대폰 열기) → 주변 소음·기준 목소리 → 첫 진단 글자 23·단어 8·문장 3 → 이미 좋은 소리 클리어 · 단계별 맞게 낸 개수 → 연습 순서 → 하루 목표·알림
- **매일 학습**: 홈 학습 경로(넓은 화면은 대시보드: 단원 카드·최근 녹음 표·소리 지도) · 1분 발성 준비 · 새 소리 기초선 3단어×3번(피드백 없음) · 레슨(단면도·모음 입모양 애니메이션·헷갈리는 모음 비교·ㅅ 실시간 쉬익 미터·진동으로 느끼기) · 따라 말하기(모음은 실시간 모음 지도 점) · 결과(한 소리씩 비교·확실하지 않음 설명·소리 모양 막대·모음 위치·사람 귀 링크) · 완료·일기·내일 할 것 · 복습 3개 · 일주일 체크(기초선 vs 지금) · 이틀 넘게 쉬면 ‘다시 만나서 반가워요’(목표 줄이기)
- **발성·억양**: 목소리 앞으로(처음 기준 대비 울림 위치·거리) · 끝소리(글자별 크기) · 묻는 말 끝 올리기(높이 곡선) · 길게 끌지 않기(글자 길이·빠르기) · ㅅ 쉬익 미터(kHz)
- **내 글로 연습**: PPT·PDF·사진(OCR)·붙여넣기 → 슬라이드 범위 → 읽으면서 녹음 또는 파일 올리기 → 문장마다 달라진 발음·건너뜀·원고에 없는 말·끝소리·빠르기 흐름 → 달라진 단어로 바로 연습
- **성장 기록**: 처음 vs 지금 자음·단어 맞게 낸 수, ㅅ 기초선 vs 연습 후, 모음 삼각형(ㅣ·ㅏ·ㅜ) 넓이, 기록 내보내기 zip
- **사람 귀 확인**: 받아쓰기 링크(7일, 무작위 순서, 정답 비공개, QR) → 로그인 없는 듣는 사람 화면 → 사람 귀 vs 앱 · 듣는 사람별
- **설정**: 목표·알림(웹 푸시 구독·시험 알림)·진동·큰 글자 · 내 목소리에 맞추기 · 연구 모드·심의 번호 · 녹음 원본 보관 30일/90일/1년/내가 지울 때까지 · 녹음 지우기·계정 삭제
- **인터넷 끊김**: 녹음을 기기(IndexedDB)에 보관 → 연결되면 자동 업로드(같은 녹음 두 번 안 받음) · 보관 중 목록 · 서비스 워커가 설치 때 화면 79개와 JS·CSS를 미리 받고, 로그인 뒤 소리 40개 설명·발성 문항을 받아 둠 → **한 번도 안 열어 본** 소리 지도·레슨·발성 화면도 인터넷 없이 열림(브라우저로 확인)
- **짝 낱말 점수 비교 (발음 판정의 중심)**: 받아쓰기 모델(Zipformer)을 onnxruntime으로 직접 돌려, 정해진 글자열의 확률을 트랜스듀서 격자로 계산. 낱말마다 음절 하나의 첫소리(ㄱ·ㄲ·ㅋ, ㄷ·ㄸ·ㅌ·ㅅ, ㅂ·ㅃ·ㅍ·ㅁ, ㅈ·ㅉ·ㅊ, ㅅ·ㅆ, ㄹ·ㄴ)나 모음(ㅓ·ㅗ·ㅜ·ㅡ·ㅏ)을 바꾼 짝과 비교하고, 모델의 ‘아는 단어 습관’(내부 언어모델)은 빼서 계산. 짝이 확실히(3 이상) 더 그럴듯하면 받아쓰기가 ‘같음’이라 했어도 ‘바뀜’으로 고치고, 반대로 받아쓰기가 ‘바뀜’이라 했는데 그 짝이 확실히 덜 그럴듯하면 ‘확실하지 않음’으로 둠. 된소리(ㄱ↔ㄲ)·모음까지 봄. 문장 하나 0.5~1초
- **소리 단위 교차 확인 (예비)**: 한국어 모델을 쓸 수 없을 때만 다국어 음소 인식 모델 Allosaurus(uni2005)를 torch 없이 numpy로 다시 구현해서, 목표 발음에 맞춰 정렬(CTC 강제 정렬)한 뒤 소리마다 짝 소리와 비교. 받아쓰기는 ‘같음’인데 소리 단위로는 짝 소리로 뚜렷하면 ‘확실하지 않음’ + 결과 화면에 이유. 3초 녹음에 약 0.1초
- **받아쓰기 교차 확인**: 받아쓰기가 ㅅ·ㅆ을 맞게 들었다고 해도, 녹음에서 직접 잰 바람 소리가 거의 없거나(막힌 소리) 중심이 4kHz보다 낮으면(‘쉬’ 쪽) ‘같음’을 ‘확실하지 않음’으로 바꾸고 결과 화면에 이유를 보여줌
- **관리자**: 단어·문장 등록·수정·삭제·검토 승인, 신고 확인, 통계
- 녹음 AES-256-GCM 암호화 저장, 보관 기간 지나면 원본 자동 삭제
- 화면 확인: 휴대폰(390px)·넓은 화면(1440px)에서 새 화면 33개 모두 열어 콘솔 오류 없음, 가짜 마이크로 발성·기초선·직접 정한 단어·받아쓰기 링크 흐름까지 실제 녹음→분석 확인

## 아직 안 된 것 (솔직하게)
| 항목 | 상태 |
|---|---|
| 음소 판정 | 한국어 받아쓰기 모델로 **목표 낱말 vs 소리 하나 바꾼 짝 낱말 점수를 직접 비교**(아래). 표기와 발음이 다른 음절(연음·된소리되기 등)은 짝을 만들 수 없어 건너뜀. 시험 표본이 작고(바른 녹음 4문장), ‘틀리게 말한 진짜 녹음’으로는 시험하지 못함 — 목표 글자를 바꿔 흉내 낸 18건 중 17건 잡음, 바른 발음 80음절 잘못 걸림 0 (잡음 섞어 10dB까지 0, 5dB에서 1) |
| 내 목소리에 맞추기 | 받아쓰기 모델 재학습이 **아님**. 맞게 낸 모음(모음마다 3번 이상)으로 모음 지도 목표 칸을 옮기는 개인 보정. 결과 화면과 실시간 모음 지도 모두 이 칸을 씀 |
| 카카오·구글 로그인 | 코드 완료, 키가 없어 실제 왕복은 미시험 |
| 웹 푸시 | 구독·발송 코드 완료, 실제 기기 도착은 미시험. 아이폰은 홈 화면에 추가한 앱에서만 됨 |
| 이메일 | 실제 메일 회사(SMTP) 계정으로는 미시험 — 로컬 SMTP 서버로만 왕복 확인. 문자(SMS) 인증은 없음 |
| 진동 | `navigator.vibrate` 지원 브라우저(안드로이드)만. 아이폰·데스크톱은 기호만 움직임 |
| 오프라인 | 진단·연습 녹음 화면은 문항을 서버에서 받아야 해서 처음엔 인터넷 필요(녹음 자체는 끊겨도 보관). 글꼴은 쓸 때 저장해서, 처음 보는 글자는 기본 글꼴로 보일 수 있음 |
| 내 글로 연습 | 긴 녹음은 받아쓰기 정확도가 떨어질 수 있음. 손글씨 사진은 잘 못 읽음 |
| Docker · 서버 | `docker-compose.prod.yml`(Caddy HTTPS) · `infrastructure/server/setup.sh`(Oracle 무료 서버 한 번에 세우기) 작성. 이 환경에 Docker가 없어 실제로 띄워 보지는 못함 → [배포 문서](docs/deployment.md) |
| 문항 검토 | 보드 확정본도 언어재활사 검토 전. 앱이 채운 단어는 '검토 전' |

## 가져다 쓴 모델·라이선스
| 이름 | 쓰는 곳 | 라이선스 |
|---|---|---|
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) · Zipformer 한국어 모델 | 받아쓰기 | Apache-2.0 |
| [Allosaurus](https://github.com/xinjli/allosaurus) uni2005 | 소리 단위 교차 확인 (`analyzer/malang_analyzer/phones.py` 는 이 코드의 특징 추출·모델 구조를 numpy로 옮긴 것) | **GPL-3.0** |
| [Praat](https://www.fon.hum.uva.nl/praat/) · parselmouth | 음높이·포먼트 | GPL-3.0 |
| Tesseract (kor) | 사진 원고 글자 읽기 | Apache-2.0 |
| [ZIPA](https://github.com/lingjzhu/zipa) ZIPA-CR small | 음소 엔진 (IPA). `ns` 모델(CC BY-NC-SA)은 쓰지 않음 | 코드 MIT · 가중치 CC BY 4.0 |
| [slplab 한국어 음소 Wav2Vec2](https://huggingface.co/slplab/wav2vec2-XLSR-300m_KoreanPhonene_spoken_by_foreigners) | 음소 엔진 (선택) | **표기 없음 — 배포 전 확인 필요** |
| [facebook/wav2vec2-xlsr-53-espeak-cv-ft](https://huggingface.co/facebook/wav2vec2-xlsr-53-espeak-cv-ft) | 음소 엔진 (선택) | Apache-2.0 |

GPL-3.0 구성 요소가 있어서, 분석 워커를 배포할 때는 GPL-3.0 조건(소스 공개 등)을 따라야 한다. 이 저장소에는 아직 라이선스 파일이 없다.
