# 음소 인식 엔진 (PLAN.md Phase 3 구현 + 시험 결과)

> 2026-11-27 · 브랜치 `feat/phonetic-engine`

## 무엇이 들어갔나
| 위치 | 내용 |
|---|---|
| `analyzer/phonetic/` | 엔진. 전처리(soxr 고품질 리샘플·음질 검사) → 모델 Adapter(목표 없음) → 정규화(IPA/자모 → 한국어 음소, 한글 추정) → 목표 발음(표준발음법 + 허용 변이) → 정렬(조음 자질 비용) → 모델 합의 |
| `analyzer/phonetic_api/` | 내부 FastAPI: `POST /api/phoneme/recognize`(목표 단어 넣으면 400) · `POST /api/phoneme/compare` · `POST /api/pronunciation/analyze` · `GET /api/models` · `GET /api/health` |
| `backend/src/modules/phoneme/` | NestJS 프록시 (같은 경로, 로그인 필요) |
| `frontend/src/app/lab/` | **발음 엔진 실험실** 화면 (설정 → 발음 엔진 실험실) |
| `analyzer/bench/` | 비교 시험 도구 `run_bench.py` + 합성 시험 세트 `synth/` + 결과 `results/` |
| `docker-compose.yml` | `phonetic` 서비스 추가 (처음 시작할 때 ZIPA 모델을 받음) |

기존 화면·학습 흐름(/attempts 워커)은 바꾸지 않았다.

## 직접 써 보기
```bash
git checkout feat/phonetic-engine
cp .env.example .env               # 처음이면 값 채우기 (docs/deployment.md)
docker compose --env-file .env up --build
# http://localhost:3000 → 로그인(또는 로그인 없이 시작) → 설정 → 발음 엔진 실험실
# 휴대폰으로 쓰려면 같은 와이파이에서 http://<PC IP>:3000 (마이크는 https 또는 localhost 에서만 켜지는 브라우저가 많음)
```
- 기본으로 켜지는 모델: **ZIPA-CR small**(처음 시작할 때 Hugging Face 에서 받음, CC BY 4.0) · Allosaurus(numpy) · Zipformer(기준선).
- slplab·espeak Wav2Vec2 까지 쓰려면: `WITH_HF_MODELS=1 docker compose --env-file .env up --build` (torch 가 들어가서 이미지가 커짐, 처음 실행 때 모델을 받음).
- 상태 확인: `docker compose exec phonetic curl -s localhost:8001/api/models`

## 같은 시험을 내 PC 에서 (ZIPA·slplab 포함)
```bash
docker compose exec phonetic python -m bench.run_bench /path/to/set --models zipa-cr-small,slplab-ko,allosaurus-np,zipformer-ko --snr clean,20,10 --out /tmp/r.json
```
녹음 세트 형식: 폴더 안에 wav 들 + `manifest.json` `[{"file","target","spoken","type","truthJamo":"ㅌㅏㄱㅘ"}]`.
`truthJamo` 는 **사람이 들은 대로 적은 정답**(목표 단어 아님). 합성 세트는 `bench/synth/`(TTS 필요)로 만들 수 있다.

## 시험 결과 (2026-11-27, 이 작업 환경)
### 무엇으로 시험했나
- **ZIPA·slplab·espeak 모델은 시험하지 못했다** — 작업 환경에서 Hugging Face 가 막혀 있음. Adapter 는 가짜(무작위) 모델로 입출력 연결만 확인(`tests/engine/test_adapters_plumbing.py`).
- 합성 세트 190개: 오프라인 한국어 TTS(mimic3 kss_low)로 **목표 단어와 일부러 틀린 발음**을 만듦. 단어만 따로 합성하면 사람이 들어도 어려운 수준이라(Zipformer 정상 단어 정답 4%) 문장 틀 "이번에 고른 말은 바로 ○○." 안에 넣고 단어 부분만 채점.
  - 정답 = TTS 가 실제로 쓴 eSpeak 음소열. eSpeak 는 ㅉ 을 ㅈ 과 구분하지 않아서 '짜다' 는 정답상 '자다'.
  - 유형: 정상 27 · 자음 대치 18 · 평/격/경 13(+기준 6) · 모음 대치 10 · 받침 생략 8 · 첨가 6 · 정상 음운 변동 7, 각 속도 1.0/0.85, 잡음 없음/20dB/10dB.
- **합성음은 실제 청각장애인 발화가 아니다.** 아래 숫자는 모델·설계를 서로 비교하는 데만 쓰고, 실제 성능으로 읽으면 안 된다.

### 단어 부분 결과 (잡음 없음)
| 모델 | PER | 오류 감지 | 실제 소리까지 맞힘 | 정상인데 오류로 봄 | 확실하지 않음 | 정상 단어 전부 맞음 |
|---|---|---|---|---|---|---|
| allosaurus (원본) | 0.69 | 68% | 48% | 38% | 23% | 6% |
| allosaurus-np (앱 포팅) | 0.65 | 69% | 51% | 35% | 25% | 9% |
| zipformer-ko (기준선) | 0.48 | 84% | 48% | 35% | 0% (점수가 없음) | 23% |
| **합의: allosaurus-np + zipformer** | — | 65% | 44% | **20%** | 갈린 곳 | — |

잡음 10dB 에서 Zipformer 는 '정상인데 오류' 가 60% 로 올라가고, Allosaurus 는 확실하지 않음이 46% 로 늘었다.

### 발견
1. **평·격·경 구분이 가장 약함.** 혼동표에서 ㄲ→ㄱ(세 모델 모두), Zipformer ㅌ→ㄷ·ㅊ→ㅈ, Allosaurus ㄱ→ㅋ·ㅈ→ㅅ. 된소리 대비 유형 감지 33~75%.
2. **받침 생략은 잘 잡음**(세 모델 감지 100%, 실제 소리까지 81~88%). 첨가는 모두 '첨가 있음' 은 잡지만 Allosaurus 는 정상에서도 첨가를 많이 냄.
3. **단어 편향 실제 사례:** Zipformer 가 문장 틀 시험에서 비단어 '우탄'을 "우산", '카방'을 "가방", '김티'를 "김치" 로 적음. 반대로 '다동차', '보자', '코기', '무자' 는 그대로 적기도 함 → 항상은 아니지만 생긴다.
4. **불확실 기준값 τ 는 감지율과 오검출을 맞바꾸는 손잡이:** allosaurus-np 에서 τ 0.3/0.5/0.7/0.9 → 감지 74/69/57/37%, 오검출 43/35/23/13%, 확실하지 않음 12/25/47/72%.
5. **모델 합의가 한 모델 기준값 올리기보다 나음:** 합의(감지 65%, 오검출 20%) vs τ=0.7(57%, 23%). → 엔진 기본 출력에 `consensus` 를 넣었다.
6. 말을 느리게(0.85배) 해도 좋아지지 않았다 (PER 0.63→0.66, 0.46→0.50).
7. 엔진 원칙 시험 통과: recognize 에 목표 단어 → 400, 인식 층이 목표·표준발음 함수를 import 하지 않음, 무음은 결과를 만들지 않음, [ʃ] 같은 소리는 한글로 억지로 옮기지 않음.

### 다음에 할 일
- **ZIPA·slplab 을 같은 세트로** (위 명령 한 줄). PLAN 상 1순위.
- **사람이 녹음하고 사람이 전사한 세트**(PLAN §8.1 S1) — 합성음 결과를 대체해야 함.
- 된소리 대비가 가장 약하므로, 이 부분은 음향 측정(VOT·성대 긴장) 보조 신호를 붙이는 것을 검토.

---

## 내 목소리로 직접 시험하기 (2026-11-27 추가)

### 가장 짧은 방법 — Docker·DB·로그인 없이 PC 에서
```bash
git clone https://github.com/suhyunle/Speech_Therapy && cd Speech_Therapy && git checkout feat/phonetic-engine
cd analyzer && python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-lab.txt
python -m phonetic.lab            # 모델 받기(처음 한 번, 약 500MB) → http://localhost:8001 을 PC 브라우저로
```
- 휴대폰으로: `python -m phonetic.lab --https` → 출력되는 `https://<PC IP>:8443` 을 같은 와이파이에서 열고, 인증서 경고에서 ‘고급 → 계속’. 로그인 없음. 마이크 권한을 물으면 허용. 마이크가 안 켜지면 휴대폰 녹음 앱으로 녹음한 파일을 ‘녹음 파일 올리기’로.
- slplab 까지: `pip install torch transformers && python -m phonetic.lab --slplab`
- 모델이 **실제 가중치로 추론되는지** 확인: `python -m phonetic.lab --check` (모델별 가중치 파일·크기·추론 시간·원본 출력)

### 첫 시험 순서: 가방 · 까방 · 카방
1. 목표 단어 칸은 건드리지 않고, **가방**을 녹음 → 녹음 카드에서 ‘내가 낸 소리: 가방’ 누르기
2. **까방**, **카방**도 똑같이
3. 카드마다 모델별 **첫소리**(ㄱ·ㄲ·ㅋ)와 원본 기호·후보가 나온다. 맨 아래 표에 세 녹음이 나란히 정리된다
4. 아무 카드에서 **목표 단어 붙여 비교**(기본 ‘가방’) → “처음 인식 결과 그대로: 예” 와 비교 결과만 추가되는지 확인
5. 표 아래 **‘모두 일치했는데 모두 틀린 녹음’** 숫자가 모델 일치와 실제 정답을 구분해 준다. CSV 로 내려받을 수 있다

### 확인한 것 / 못 한 것
| 단계 | 상태 |
|---|---|
| 빈 폴더에서 `pip install -r requirements-lab.txt` → `python -m phonetic.lab` → 모델 받기 → 서버 시작 | ✅ 새 가상환경으로 직접 실행 (Linux) |
| `--https` 자체 서명 인증서로 페이지 열기 → **마이크 녹음 → 분석** | ✅ Chrome + 가짜 마이크(합성음 파일)로 확인 |
| 파일 올리기 · 내가 낸 소리 표시 · 정리 표 · 목표 붙여 비교(재인식 없음, 결과 동일) | ✅ 브라우저로 확인 + 테스트 |
| 실패한 모델을 응답 목록·합의에서 제외 | ✅ 테스트 (`tests/engine/test_session_flow.py`) |
| NestJS 프록시 → 분석 서버 | ⚠️ 타입 검사만. 개발 환경에서 Prisma 엔진을 받을 수 없어 NestJS 를 띄우지 못함 (앱 화면은 같은 경로를 흉내 낸 중계로 확인) |
| **ZIPA · slplab 실제 가중치 추론** | ❌ 개발 환경 프록시가 huggingface.co 를 막음 (`403 no rule allows this host`). PC 에서 `--check` 로 확인 필요 |
| 실제 휴대폰에서 자체 서명 https 로 마이크 | ❌ 미확인 (기기·브라우저에 따라 막을 수 있음 → 파일 올리기로 대체) |
| Windows·macOS 에서 실행 | ❌ 미확인 |
| **사람 목소리** | ❌ 아직 없음 — 아래 표는 전부 합성음 |

### 결과는 따로 본다
**① 합성음 (TTS, 사람 아님)** — 가방·까방·카방, 문장 틀 안, 속도 2가지, 모델이 들은 첫소리

| 낸 소리 | allosaurus | allosaurus-np | zipformer-ko(기준선) |
|---|---|---|---|
| 가방 (ㄱ) | ㄱ · ㄱ | ㄱ · ㄱ | ㄱ · ㄱ |
| 까방 (ㄲ) | ㄱ · 놓침 | ㄱ · 놓침 | 놓침 · 놓침 |
| 카방 (ㅋ) | ㅋ · ㅍ | ㅋ · ㅋ | **ㄱ · ㄱ** (‘가방’으로 적음) |

- 된소리(까)는 어느 모델도 ㄲ 으로 내지 못했다. Zipformer 는 카방을 두 번 다 ‘가방’으로 고쳐 적었다.
- 단어만 따로 합성한 음성(품질 낮음)으로는 allosaurus-np 0/3, zipformer 0/3 이었고, ‘가방’을 둘 다 ㅋ 으로 들어 **“일치했지만 틀림” 1건**이 나왔다.

**② 사람 녹음** — 아직 없음. 실험실 표의 CSV 가 이 칸을 채운다.

**③ 모델 간 일치 ≠ 실제 구분 성능.** 화면과 API 는 둘을 따로 낸다: `consensus`(모델끼리 같은지) / ‘내가 낸 소리’ 대비 맞음(실제 성능).
