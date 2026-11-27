# PLAN.md — 말랑말랑 음소 인식 엔진 (Phonetic Recognition Engine)

> v2 · 2026-11-27 (v1: 2026-11-26) · 대상 저장소: `suhyunle/Speech_Therapy` (커밋 `eca54a3`, 2026-11-19)
> 상태: **계획 단계 — 기존 코드는 수정하지 않았다.**
> v2에서 바뀐 것: 후보 모델을 실제로 돌려 본 **예비 실측(§3.7)** 추가, 라이선스 확인(ZIPA), 모델 우선순위 재조정, 불확실성 판정식·오류 분류 체계·표본 크기·의사결정 가중치 구체화

### 표기 규칙
| 표시 | 의미 |
|---|---|
| ✅ **확인됨** | 이 문서 작성 시 코드·모델 카드·저장소·논문 초록에서 직접 확인한 사실 |
| ⚠️ **검증 필요** | 공개 정보로 확인되지 않았거나, 실제 음성으로 실험해야 알 수 있는 것 |
| 💡 **제안** | 설계 판단(사실 아님). 실험 결과에 따라 바뀔 수 있음 |

이 문서의 어떤 모델 성능 수치도 **우리 데이터에서 잰 값이 아니다.** 모델 카드·논문의 자체 보고값은 출처와 함께 "보고값"으로만 적었다.

---

## 0. 요약 (TL;DR)

1. **기존 앱은 이미 "엔진 교체가 가능한 구조"다.** NestJS API → Redis 대기열 → Python 분석 워커(`analyzer/`) 구조이고, 인식기는 `Recognizer.recognize(audio)` 인터페이스로 분리돼 있다. 표준발음법 엔진·편집거리 정렬·Praat 측정·`unsure` 처리·청자 받아쓰기(listen-links)·연구 동의 기능은 재사용한다.
2. **현재 주 인식기는 단어 받아쓰기 모델(sherpa-onnx Zipformer 한국어, BPE)** 이라 실제 단어 쪽으로 기운다. 코드와 문서 모두 이 한계를 이미 적어 두었다.
3. **새 원칙과 부딪히는 기존 로직 3개가 있다** (§2.2). 특히 `rival_cross_check`는 **목표 단어를 인식 모델 점수 계산에 넣어** 판정을 바꾼다. 이걸 유지할지 정해야 한다.
4. 💡 **추천 구조:** `analyzer/phonetic/` 에 독립 엔진 패키지를 새로 만든다. 모델마다 Adapter를 두고, 원본 출력(raw) → 정규화 → (목표가 있을 때만) 정렬·분석 순서로 단방향 처리한다. 이 엔진을 기존 워커와 새 FastAPI(내부 서비스) 양쪽에서 쓴다.
5. 💡 **모델은 아직 정하지 않는다.** 1차 비교 후보는 다섯 개다:
   - (A) slplab 한국어 음소 Wav2Vec2
   - (B) Allosaurus
   - (C) facebook wav2vec2-xlsr-53-espeak-cv-ft
   - (D) ZIPA
   - (기준선) 현재 Zipformer

   같은 녹음과 **사람이 전사한 실제 발음**으로 비교해 고른다.
   **v2 예비 실측 후 우선순위 (§3.7):**
   - 1순위: **D. ZIPA-CR**(라이선스 CC BY 4.0 확인, ONNX int8 제공)와 **A. slplab**(라이선스 확인 전 조건부)
   - 2순위: C
   - 보조 전용: **B. Allosaurus**(정상 낭독에서도 오류가 많고 잡음에서 모음을 지어냄, 8kHz 경로에서 ㅅ 에너지 대부분 손실)
   - 기준선 Zipformer는 잡음(SNR 5dB)에서 **들리지 않은 문장을 그럴듯한 실제 단어로 만들어 냈다** → 단어 편향을 실제로 확인
6. 가장 큰 위험은 모델이 아니라 **데이터**다. 청각장애인 발화를 실제 발음대로 전사한 공개 한국어 데이터셋은 이번 조사에서 찾지 못했다 ⚠️. 그래서 Phase 3과 함께 **전사 데이터 수집을 시작해야 한다.**

---

## 1. 기존 프로젝트 구조와 재사용 가능한 기능

### 1.1 구조 (✅ 확인됨, `docs/architecture.md`·코드 기준)

```
frontend/  Next.js 14 · React · Tailwind · React Query · Zustand
  └ 녹음: getUserMedia(AEC/NS/AGC 끔) → AudioWorklet → 16kHz 모노 PCM16 WAV
backend/   NestJS 10 · Prisma 5 · PostgreSQL 16 · Redis
  └ POST /api/attempts (WAV) → 암호화 저장(AES-256-GCM) → LPUSH malang:jobs
analyzer/  Python 3.13 워커 (BRPOP → 분석 → DB 저장 → PUBLISH)
  └ malang_analyzer/
     audio.py        녹음 검사(clipped/too_quiet/noisy/too_short), Praat 측정, 쉬익(ㅅ) 미터, 음절핵
     recognizer.py   Recognizer 인터페이스 + SherpaRecognizer(Zipformer, greedy, LM 없음)
     pronounce.py    자체 표준발음법 엔진(연음·비음화·유음화·경음화·격음화·구개음화·ㅎ탈락·7종성)
     align.py        정답 음소 vs 들린 음소 편집거리 정렬 (same/allowed/sub/del/ins/unsure)
     phones.py       Allosaurus uni2005를 numpy로 실행(torch 없음), kore1280 목록 제한, CTC 강제정렬
     rnnt_score.py   Zipformer로 '목표 낱말 vs 짝 낱말' 점수 비교 (ILM 보정)
     pipeline.py     6단계 분석(검사→인식→정답→정렬→측정→피드백)
     feedback.py · script.py(긴 원고) · worker.py
```

### 1.2 재사용 판단

| 기존 기능 | 위치 | 판단 | 비고 |
|---|---|---|---|
| Recognizer 인터페이스 | `recognizer.py` | **확장 재사용** | `recognize(audio)`에 목표 단어 인자가 없다 → 원칙에 맞음. 반환형에 frame 점수·후보·logits 필드 추가 필요 |
| 녹음 품질 검사 | `audio.quality` | **재사용** | SNR·클리핑·길이. Preprocessor 모듈로 옮김 |
| 쉬익 미터(ㅅ 마찰 구간·중심주파수) | `audio.hiss_meter`, `pipeline.acoustic_checks` | **재사용** | "음향 특징 분석" 확장의 첫 사례. 판정을 뒤집지 않고 보류만 함 → 원칙에 맞음 |
| 표준발음법 엔진 + 검토 고정본 | `pronounce.py`, `LessonItem.pronunciation` | **재사용** (Target Generator) | g2pk 대신 자체 구현. 형태소가 필요한 예외는 고정본으로 처리 |
| 편집거리 정렬 + 허용 발음(ㅐ=ㅔ 등) | `align.py` | **확장 재사용** | 자모 기호 일치/불일치만 본다 → 조음 자질 거리 기반 비용으로 바꿈 |
| `unsure` 개념, null+이유 저장 원칙 | `pipeline.py`, architecture 원칙 | **그대로 계승** | "분석 결과를 만들지 않는다" 원칙이 이미 있음 |
| Allosaurus numpy 포팅 | `phones.py`, `scripts/convert_allosaurus.py` | **Adapter로 이관** | 8kHz 입력 문제(§2.1-④)를 같이 검증 |
| 청자 받아쓰기(listen-links), "사람 귀 vs 앱" | backend `listen` 모듈 | **데이터 수집에 핵심** | 비장애인 청자가 "뭐로 들렸는지"를 모으는 기능이 이미 있다 → 정답 데이터 후보 |
| 연구·모델 개선 동의, 녹음 보관기간, 내보내기 | `consents`, `/me/export` | **재사용** | 학습 데이터 수집의 법적 기반 |
| Attempt.result(JSON)·modelVersion | Prisma `Attempt` | **재사용** | 새 결과 스키마를 `result.phonetic`에 버전과 함께 저장 |
| UI·교육 콘텐츠·`Heard.tsx` 표시 | frontend | **유지** (원칙) | 새 필드는 기존 필드와 겹치지 않게 추가만 함 |

---

## 2. 현재 음성 인식 방식의 문제점

### 2.1 구조적 문제 (✅ 코드에서 확인)

1. **단어 받아쓰기 모델 사용.** 주 인식기는 `sherpa-onnx-zipformer-korean-2024-06-24`(BPE 토큰)다. 외부 LM은 없지만 트랜스듀서 디코더 안에 **내부 언어모델**이 있어서 아는 단어로 맞춰 적는다. `recognizer.py` 주석과 `requirements.md`의 "한계"에도 적혀 있다. 그래서 `타과` → `사과` 같은 보정이 구조적으로 생길 수 있다 ⚠️(실측 필요).
2. **들린 결과를 다시 표준발음법에 통과시킨다.** `pipeline.py`는 `heard_pron = standard_pronunciation(heard)`로 인식된 **철자**를 표준 발음으로 바꾼 뒤 비교한다. 음소 인식기라면 필요 없는 단계다. 또 사용자가 실제로 낸 소리가 아니라 "그 철자의 표준 발음"을 비교하게 된다.
3. **원본 점수·후보를 남기지 않는다.** `Recognition`에는 `text·tokens·timestamps`만 있다. 토큰별 확률, N-best, logits가 없어서 불확실성을 근거 있게 계산할 수 없다.
4. **8kHz 경로에서 마찰음 정보가 잘린다.**
   - `phones.py`는 Allosaurus 특징을 만들려고 16k→8k로 낮추고 3.8kHz 저역통과를 건다. 원본 Allosaurus도 `pm_config.json`이 `sample_rate: 8000`이다 ✅.
   - ✅ **실측:** 한국어 낭독 4개에서 고역 중심 프레임(ㅅ·ㅆ·ㅊ류, 114개)을 뽑았다. 이 프레임 에너지의 **중앙값 93%가 3.8kHz 위**에 있었다. Allosaurus는 마찰음 에너지 대부분을 보지 못한다.
   - ✅ 4–8kHz 대역만 있는 인공 '쉬익' 소리를 넣으면 Allosaurus는 `ɛ a` 같은 **모음을 출력**했다(§3.7-3).
5. **브라우저 다운샘플링이 단순 구간 평균(boxcar)이다.** `frontend/src/utils/audio.ts`의 `downsample`이 그렇다.
   - ✅ **계산값(48k→16k, 3탭 평균):** 4kHz −0.8dB, 7.5kHz −3.0dB로 감쇠는 작다.
   - 문제는 **앨리어싱**이다. 9kHz 성분이 −4.6dB, 12kHz 성분이 −9.5dB밖에 줄지 않고 0–8kHz 대역으로 접혀 들어온다. ㅅ의 8kHz 이상 에너지가 가짜 고역 성분으로 섞인다.
   - 44.1kHz 기기는 비율이 정수가 아니라서 더 불규칙하다.
   - 💡 Phase 3에서 polyphase/windowed-sinc 리샘플러로 바꿔 A/B 측정한다(UI 변화 없음).
6. **"확실하지 않음" 판정이 길이 휴리스틱 위주다.** 음절이 0.07초보다 짧으면 `unsure`로 둔다. 모델 확률 기반 판정(GOP 등)은 문서에 "미구현"이라고 적혀 있다.
7. **평가 도구가 없다.** 단위 테스트(정렬·발음 규칙·특징)는 있다. 하지만 PER·음소별 F1을 재는 벤치마크와 사람이 전사한 정답 세트는 없다.

### 2.2 새 개발 원칙과 부딪히는 기존 로직 — **결정 필요**

| 로직 | 하는 일 | 부딪히는 원칙 | 💡 제안 |
|---|---|---|---|
| `rival_cross_check` (`rnnt_score.judge_words`) | **목표 낱말**과 '소리 하나 바꾼 짝 낱말'의 점수를 받아쓰기 모델로 직접 계산 → `same`을 `sub`로, `sub`를 `unsure`로 바꿈 | "목표 단어를 인식 모델에 입력해 결과를 유도하지 말 것" | 인식(recognize) 결과는 절대 바꾸지 않는다. 비교 단계의 **별도 증거(`targetConditionedEvidence`)** 로만 남기고 화면에 "목표 대비 검증"으로 구분 표시. 기본값은 끔. 켤지는 Phase 4 실험 후 결정 |
| `phone_cross_check` (Allosaurus 강제정렬) | 목표 발음 순서로 CTC 강제정렬 → 짝 소리가 더 그럴듯하면 `same`을 `unsure`로 | 같은 원칙(목표 조건부) | 위와 같이 증거 필드로 분리. 단, 판정을 '보류'만 하므로 위험은 낮음 |
| `standard_pronunciation(heard)` | 인식된 철자에 음운 규칙 적용 | "모델 원본 출력 보존", 사실상의 정규화 | 음소 모델 경로에서는 쓰지 않는다. 기존 Zipformer 기준선 경로에서만 유지하고 결과에 `derivedFromSpelling: true` 표시 |

> 목표 조건부 점수(GOP, 강제정렬)는 발음 평가 연구에서 표준적으로 쓰는 방법이다. 따라서 **"인식 결과를 만들거나 바꾸는 데는 쓰지 않는다, 비교 단계의 보조 증거로만 쓴다"** 는 선을 지키면 원칙과 함께 쓸 수 있다. 이 선을 어디에 그을지는 사용자(제품 책임자)가 정할 일이다.

---

## 3. 후보 모델별 기술적 적합성

### 3.1 요약표

| 항목 | **A. slplab Wav2Vec2 XLS-R 한국어 음소** | **B. Allosaurus** | **C. wav2vec2-xlsr-53-espeak-cv-ft** (추가 제안) | **D. ZIPA** (추가 제안) | 기준선: 현재 Zipformer |
|---|---|---|---|---|---|
| 출력 단위 | 한글 자모 (vocab 82개) ✅ | IPA 폰 ✅ | IPA (eSpeak 음소 표기) ✅ | IPA 폰 ✅ | BPE 철자 ✅ |
| 구조 | XLS-R 300M + CTC ✅ | BiLSTM + 언어별 allophone 층 (uni2005) | XLSR-53 + CTC ✅ | Zipformer, CTC(ZIPA-CR)·트랜스듀서(ZIPA-T) ✅ | Zipformer 트랜스듀서 ✅ |
| 크기 | 0.3B, F32 ✅ | 작음(기존 코드에서 numpy 실행 중) ✅ | 약 300M급 ⚠️ | 64M / 300M ✅ | int8 ✅ |
| 라이선스 | **표기 없음** ✅(카드·API에 license 필드 없음) → 사용 전 확인 필수 | **GPL-3.0** ✅ | Apache-2.0 ✅ | 코드 MIT ✅ · 가중치 **CC BY 4.0** ✅ (단 `ns` 모델은 **CC BY-NC-SA 4.0**, 비상업) | ⚠️ 확인 필요 |
| 예비 실측(§3.7) | ❌ 실행 못 함(HF 차단) | ✅ 실행 | ❌ 실행 못 함(HF 차단) | ❌ 실행 못 함(가중치 HF) | ✅ 실행 |
| 학습 데이터 | AIHub '영어 원어민의 한국어 발화' 약 122시간(train) ✅ | 다국어(한국어 포함 여부 ⚠️) | Common Voice 다국어, eSpeak 표기 ✅ | IPAPack++ 17,132시간, 88개 언어 ✅ | 한국어 받아쓰기 |
| 한국어 특화 | 높음 | 낮음(목록 제한 모드만) | 낮음~중간 ⚠️ | 중간 ⚠️(한국어 포함 여부 확인 필요) | 높음(단, 단어 수준) |
| timestamp | CTC 프레임에서 계산 가능(약 20ms) ⚠️ | 있음, README도 "근사값"이라고 함 ✅ | CTC 프레임에서 계산 가능 ⚠️ | CTC 변형은 가능 ⚠️ | 있음 ✅ |
| Top-K·점수 | logits 직접 접근 가능(transformers) | `--topk` 옵션, 프레임별 확률 ✅ | logits 접근 가능 | ⚠️ | 우리 코드에서 격자 점수 계산 중 ✅ |
| 한글로 못 적는 소리 | ❌ 자모 밖 소리는 표현 못 함 | ✅ 전체 IPA 모드 | ✅ | ✅ | ❌ |
| 청각장애 발화 적합성 | ⚠️ 미검증 (L2 영어화자 데이터) | ⚠️ 미검증 | ⚠️ 미검증 | ⚠️ 미검증 | 낮음(단어 편향) |

### 3.2 Model A — `slplab/wav2vec2-XLSR-300m_KoreanPhonene_spoken_by_foreigners`

**✅ 확인한 것**
- Wav2Vec2-XLS-R-300m을 CTC로 미세조정했다. 0.3B 파라미터, F32 safetensors.
- 학습 데이터는 AIHub '영어 원어민의 한국어 발화'다. 분할: train 124,626개(121.75시간) / valid 15,066개 / test 15,091개.
- 모델 카드 보고값(우리 측정 아님): test WER 0.0315, CER 0.0230, PER 0.0315. valid WER은 0.1156.
- 라이선스: 모델 카드와 HF API 메타데이터 모두 license 필드가 없다.
- 파일 구성: `vocab.json`, `tokenizer_config.json`, `special_tokens_map.json`, `preprocessor_config.json`. `tokenizer.json`은 없다. 마지막 수정 2025-03-11.
- **vocab 구조 분석 (82개):**
  - 특수 토큰: `<pad>`=79, `<unk>`=80, `|`=81(단어 경계)
  - **두 가지 유니코드 자모 체계가 섞여 있다.**
    - 첫가끝 자모(U+1100 블록): 초성 ᄀ–ᄒ 18개(ᄋ 없음), 중성 13개(ᅡᅢᅥᅦᅧᅩᅫᅭᅮᅯᅱᅳᅵ), 종성 6개(ᆨᆫᆮᆯᆷᆸ, **ᆼ 없음**)
    - 호환 자모(U+3131 블록): 자음 ㄱ–ㅎ, 겹받침 ㄵ·ㄺ·ㄻ·ㄼ·ㅄ, 모음 21개
  - 모델 카드 예시 출력은 호환 자모다(`ㅕ ㄱ ㅣ ㅂ ㅣ …`).

**⚠️ 검증할 것**
- 실제 추론에서 두 자모 체계 중 어느 쪽이 나오는가. 섞여 나오면 초·종성 위치 정보를 출력에서 얻을 수 있는가, 아니면 위치를 추정해야 하는가.
- 호환 자모 출력에서 초성과 종성을 어떻게 구분하는가(예: ㄱ이 초성인지 받침인지). 이 정보가 없으면 Normalizer가 **음절 구조 규칙(CV(C))으로 추정**해야 하고, 이 추정은 불확실성 원인이 된다.
- 겹받침 토큰(ㄵ·ㄺ…)이 있다는 것은 라벨 일부가 **철자 기준**일 수 있다는 뜻이다. 실제 발음으로 겹받침 둘을 다 내는 경우는 드물다. 학습 라벨이 실제 발음인지, 표준 발음(정답)인지 확인해야 한다. **라벨이 표준 발음이면 모델도 "정답 쪽으로" 기울 수 있다.** 이게 가장 중요한 검증 항목이다.
- test PER과 WER이 정확히 같고(0.0315), valid와 test 격차가 크다. 카드에 설명이 없다.
- 영어 원어민의 오류 유형(유기성·긴장성 혼동 등)과 청각장애인의 오류 유형(비음화, 모음 중앙화, 유무성 혼동 등)은 다르다. 전이가 되는지는 측정해야 한다.
- 라이선스: 저작자(slplab)에게 사용 조건을 문의해야 한다. 상업·비상업 여부와 무관하게 **배포 전 필수**다.

### 3.3 Model B — Allosaurus

**✅ 확인한 것**
- 라이선스는 GPL-3.0이다(저장소 표기). 기본 모델은 `uni2005`이고, 영어 전용 `eng2102`도 있다.
- `--timestamp=True`로 `start duration phone`을 출력한다. README도 "근사값"이라고 밝힌다.
- `--topk=K`로 프레임별 상위 K개 폰과 확률을 출력한다.
- 음소 목록 수정(`write_phone`/`update_phone`/`restore_phone`)과 폰별 prior 조정(`prior.txt`)을 지원한다.
- 미세조정(`prep_feat`·`prep_token`·`adapt_model`)을 지원한다. 단, 한 번에 한 언어만.
- 기존 앱에 이미 들어와 있다. numpy 포팅 상태이고 `kore1280` 목록 제한 모드로 쓴다. 코드 주석은 "한국어 미학습 → 보류에만 사용"이라고 적고 있다.

**✅ v2 실측으로 확인한 것** (상세 §3.7)
- 언어 ID `kor`와 `kore1280`이 둘 다 있다. `kor` 음소 목록은 61개다. **[ʃ]·[ʔ]·[ɕʰ]·장모음이 들어 있어서** 한국어 제한 모드에서도 한글로 못 적는 소리가 일부 나온다.
- timestamp의 duration은 항상 `0.045`초였다. 이것은 **음소 길이가 아니라 출력 프레임 위치**다. 음소 길이 분석에는 쓸 수 없다.
- 정상 낭독 4개, 표준 발음을 기준으로 한 근사 PER: **0.41–0.60**. 정상 발음의 절반 가까이를 다르게 출력한다 → 주 인식기로 쓰면 정상 발음 오검출이 매우 높을 것이다.
- 무음·120Hz 험에서는 빈 출력이었다(좋음). 그러나 −30dB 백색잡음에서는 `a ɪ`, 4–8kHz 쉬익 소리에서는 `ɛ a`를 출력했다 → **잡음에서 모음을 지어낸다.**
- 기존 numpy 포팅 경로는 원본 패키지와 **음소 편집거리 기준 9.5% 다르다**(4개 파일, 원본 168개 음소 기준 편집 16회). 같은 모델이라고 볼 수 없으므로 원인(리샘플러 차이로 추정 ⚠️)을 찾아야 한다.
- 💡 결론: 주 인식기 후보에서 내린다. **"전체 IPA 보조 신호"와 "모델 간 불일치 신호"** 로만 쓴다.

**⚠️ 검증할 것**
- 한국어 제한 모드(`kore1280`)와 전체 IPA 모드의 차이. 전체 모드는 "한글로 못 적는 소리"(예: [ʃ], [ɸ], 성문 파열, 비모음)를 잡을 수 있지만 오탐도 늘 수 있다.
- 8kHz 입력 때문에 생기는 마찰음 손실(§2.1-④).
- uni2005 학습 언어에 한국어가 들어 있는지. 기존 코드 주석은 "포함 안 됨"이라고 하지만 원 출처로 다시 확인한다.
- numpy 포팅 결과가 원본 allosaurus 패키지 출력과 같은지(회귀 테스트).
- GPL-3.0 영향. 서버에서만 실행하면 일반적으로 배포 의무가 생기지 않는다고 알려져 있지만, 앱에 포함해 배포하면 달라질 수 있다. 법률 검토를 권한다(이 문서는 법률 자문이 아니다).

### 3.4 Model C (추가 제안) — `facebook/wav2vec2-xlsr-53-espeak-cv-ft`

- ✅ Apache-2.0. XLSR-53을 Common Voice로 미세조정해 다국어 음소 라벨을 인식한다. 16kHz 입력. 논문은 "Simple and Effective Zero-shot Cross-lingual Phoneme Recognition".
- 💡 추가 이유: 라이선스가 명확하다. A와 같은 계열(wav2vec2 CTC)이라 Adapter 코드를 거의 공유한다. IPA 출력이 나온다.
- ⚠️ 라벨이 eSpeak G2P(글자→표준 발음)로 만들어졌다. 그래서 **"실제 소리"가 아니라 "표준 발음"을 학습했을 가능성**이 높고, 정답 쪽 편향이 생길 수 있다. 한국어가 학습 언어에 들어 있는지도 확인해야 한다.
- ✅ **v2 확인: eSpeak NG(1.51)의 한국어 변환 결과가 표준 발음과 다르다.**
  - `국물` → `ɡˈuqmuɫ`: 비음화 없음. 표준 발음은 [궁물]이다.
  - `신라` → `sˈinɾɐ`: 유음화 없음. 표준 발음은 [실라]이다.
  - `사과` → `sˈɐqwɐ`: 모음 사이 ㄱ을 [q](구개수음)로 적는다.
  - 학습 당시 eSpeak 버전은 모르지만, 한국어가 학습에 들어갔다면 **라벨 자체가 실제 소리와도 표준 발음과도 어긋났을 위험**이 있다. → 2순위로 내린다.

### 3.5 Model D (추가 제안) — ZIPA (ACL 2025)

- ✅ Zipformer 기반 다국어 폰 인식 모델이다. 트랜스듀서(ZIPA-T)와 CTC(ZIPA-CR) 두 계열, 64M·300M 두 크기가 있다. IPAPack++(17,132시간)으로 학습했고 noisy student 학습을 추가로 거쳤다. 저자들도 사회음성학적 다양성 모델링에 한계가 남아 있다고 밝혔다. 코드는 `github.com/lingjzhu/zipa`.
- 💡 추가 이유: 64M 모델이 300M급 이전 모델보다 낫다고 보고됐다(보고값). 기존 인프라(sherpa-onnx/icefall 계열 Zipformer)와 실행 환경이 가까워 ARM CPU 서버에서 돌리기 쉬울 수 있다 ⚠️.
- ✅ **v2 확인(저장소 README·LICENSE):**
  - 코드는 MIT다.
  - 가중치는 대부분 **CC BY 4.0**이다(출처 표기 시 상업 사용 가능).
  - 단, noisy-student(`ns`) 모델은 학습 데이터(MMS-ulab v2) 때문에 **CC BY-NC-SA 4.0**이다. **상업 서비스에서는 `ns`가 아닌 모델(ZIPA-CR-small/large 300k·500k)만 후보**로 둔다.
  - 저자가 **ONNX FP32/FP16/INT8 추론본**을 브라우저·폰용으로 제공한다. CTC와 트랜스듀서 둘 다 있다.
  - 가중치 배포처는 Hugging Face(`anyspeech/*`)다. 출력 기호 목록은 SentencePiece unigram 127개다.
- 💡 **1순위로 올린 이유:**
  - 라이선스가 명확하다.
  - int8 ONNX가 있어서 기존 ARM CPU 서버(onnxruntime 이미 사용 중)에 그대로 올릴 수 있다.
  - 64M 소형 모델이 있다.
  - CTC 변형이라 프레임 점수(top-K)를 얻을 수 있다.
- ✅ 출력 기호 127개(`ipa_simplified/unigram_127.vocab`) 확인 결과:
  - 격음 표시 **ʰ**, 비개방 **̚**(받침 ㄱ·ㄷ·ㅂ), 비음화 **̃**(과대비성 분석에 유용), 장음 **ː**, 무성화 **̥**, [ɕ]·[ʃ]·[ɸ]·[ʔ]가 있다.
  - 한국어 **경음(된소리) 전용 표시(͈ 또는 ˀ)는 없다.** 방출음 **ʼ**만 있다.
- ⚠️ 그래서 ZIPA가 ㄲ·ㄸ·ㅃ·ㅆ·ㅉ을 평음과 구분해서 출력하는지(ʼ로 나오는지, 아예 합쳐지는지)가 **된소리 테스트 유형의 성패를 가른다.** IPAPack++에 한국어가 들어 있는지와 함께 Phase 2 첫 실험으로 확인한다.

> 그 밖에 조사 범위 밖으로 남긴 것: Allophant(Apache-2.0, XLS-R 300m 기반, 34개 언어), POWSM, PhoneticXEUS, WhisperIPA. Phase 2 후반에 같은 기준으로 1차 거르기만 한다.

### 3.6 참고 연구 — arXiv 2403.08187

- ✅ 「Automatic Speech Recognition (ASR) for the Diagnosis of Pronunciation of Speech Sound Disorders in Korean Children」(Ahn 외).
  - 말소리장애 아동 137명이 임상 진단용 한국어 단어 73개를 발화한 데이터를 썼다.
  - wav2vec 2.0 XLS-R을 "존재하는 단어가 아니라 발음된 그대로" 인식하도록 미세조정했다.
  - 사람 전사와 약 90% 일치했다고 보고했다. 불명확한 발음 인식은 더 개선해야 한다고 적었다.
- ⚠️ 모델·코드 공개 여부는 확인하지 못했다. 저자 문의가 필요하다. 전사 단위(음소/음절)와 평가 지표의 세부 내용은 본문에서 확인해야 한다.
- 💡 시사점:
  - 우리 목표와 거의 같은 과제를 같은 계열 모델로 풀었다는 근거가 된다.
  - **고정 단어 목록 + 임상 전사**로 데이터를 만드는 방식이 우리 데이터 수집 설계의 모델이 될 수 있다.

### 3.7 v2 예비 실측 (2026-11-27)

> **이 결과는 모델 선정 근거가 아니라 "어디부터 의심할지"를 정하는 근거다.**
> - 음성은 sherpa-onnx Zipformer 한국어 모델에 들어 있는 낭독 4개(16kHz, 합계 약 17초)를 썼다. 이 음성은 기준선 모델의 배포 예제라서 **기준선에 유리하다.**
> - 정답은 사람 전사가 아니라 **"원문의 표준 발음"** 이다(정상 낭독이라 실제 발음과 거의 같다고 가정).
> - 평음/격음/경음과 ㅐ/ㅔ를 합친 **거친 공통 기호**로 비교했다.
> - 환경: 클라우드 컨테이너 2 vCPU / 7GB RAM. Hugging Face가 막혀 있어 A·C·D는 실행하지 못했다.

**① 정상 낭독 근사 PER (표준 발음 기준, 낮을수록 좋음)**

| 파일(음소 수) | Allosaurus `kor` | Zipformer(기준선) |
|---|---|---|
| 0.wav (39) | 0.487 | 0.000 |
| 1.wav (32) | 0.406 | 0.000 |
| 2.wav (70) | 0.457 | 0.000 |
| 3.wav (30) | 0.600 | 0.000 |

- 예: "주민등록증을 보여 주시겠어요?" → Allosaurus는 `ɨ m i ŋ t ɨ ʌ n o uː t̪ e …`로 첫 ㅈ을 빠뜨렸다.
- Zipformer 0.000은 자기 배포 예제라서 나온 값이다. 일반화 성능이 아니다.

**② 잡음 내성 — 깨끗한 음성 출력 대비 바뀐 비율(정답 대비 아님)**

| SNR | Allosaurus (음소 변화율, 4파일 평균) | Zipformer (글자 변화율, 4파일 평균) |
|---|---|---|
| 20dB | 0.35 | 0.02 |
| 10dB | 0.54 | 0.19 |
| 5dB | 0.71 | 0.53 |

**단어 편향의 직접 증거.** Zipformer는 SNR 5dB에서 소리가 무너져도 "모르겠음"이 아니라 **문법적으로 자연스러운 다른 문장**을 출력했다.
- "주민등록증을 보여 주시겠어요?" → **"선생님들을도와주시겠어?"**
- "지하철에서 다리를 벌리고 앉지 마라." → "지하철에서가리를벌리고한치는거야."

발화가 불명확한 청각장애인 음성에서도 같은 일이 일어날 수 있다. "실제로 낸 소리 그대로"라는 목표와 정면으로 충돌하는 동작이다.

**③ "지어내기" 검사 (2초 입력)**

| 입력 | Allosaurus `kor` | Allosaurus 전체 IPA | Zipformer |
|---|---|---|---|
| 무음 | (빈 출력) | (빈 출력) | (빈 출력) |
| 백색잡음 −30dB | `a ɪ` | `a ɪ` | (빈 출력) |
| 120Hz 험 | (빈 출력) | (빈 출력) | (빈 출력) |
| 4–8kHz 쉬익(길게 낸 "스—" 비슷) | `ɛ a` | `ə ts a` | (빈 출력) |

→ 두 모델 모두 **'스—' 같은 마찰음 단독 연습은 인식 경로로 판정할 수 없다.** 기존 앱처럼 쉬익 미터(음향 측정)로 판정하는 구조를 유지해야 한다.

**④ 속도·메모리 (2 vCPU)**
- 실시간 대비 처리시간(RTF): Zipformer int8 약 0.025, Allosaurus(torch) 약 0.03. 즉 1초 음성을 0.03초 안에 처리했다.
- 두 모델을 같이 올렸을 때 최대 메모리 약 1.1GB.
- 300M급(A·C·ZIPA-large)은 따로 재야 한다 ⚠️.

**⑤ 기존 numpy 포팅 회귀:** 원본 Allosaurus 대비 음소 편집거리 9.5%가 달랐다(16/168).

**⑥ 시도했지만 버린 실험:** 오프라인 한국어 TTS(mimic3 kss_low + eSpeak)로 비단어(타과·후박 등)를 합성해 단어 편향을 재려 했다. 하지만 합성음 품질이 낮아서 **실제 단어조차 두 모델 모두 인식하지 못했다**("사과" → Zipformer "하"). 결과를 쓰지 않았다. 단어 편향 측정은 §8.1 S1(사람 녹음)으로 해야 한다.

**실측이 계획에 준 영향**
1. Allosaurus를 주 인식기 후보에서 보조로 내렸다(§3.3).
2. 우선순위: ZIPA-CR(비 ns)·slplab → espeak-xlsr.
3. 마찰음은 "인식 + 음향 측정" 두 경로로 판단한다는 원칙을 확정했다(§6.2).
4. 전처리 리샘플러 교체를 Phase 3 작업으로 넣었다.
5. "잡음·무음에서 음소를 지어내지 않는다"를 **모델 선정 필수 조건**으로 올렸다(§8.4).

재현용 스크립트와 원본 결과(JSON)는 `analyzer/bench/prelim/`에 함께 둔다(부록 C).

---

## 4. 추천 아키텍처와 선정 근거

### 4.1 설계 원칙 → 구조 결정

| 원칙 | 구조적 장치 |
|---|---|
| 목표 단어를 인식에 넣지 않음 | `RecognizerAdapter.recognize(audio: AudioClip) -> RawRecognition` — **시그니처에 목표 인자가 없다.** 테스트로 강제(§8.5) |
| 원본 출력 보존 | `RawRecognition`은 불변(frozen) 객체. 원본 토큰 배열, 프레임별 top-K, (선택) logits 파일 경로, 모델 ID·버전·해시를 그대로 저장 |
| 맞춤법·사전·LLM 보정 금지 | Normalizer는 **기호 체계 변환표(결정적 매핑)** 만 쓴다. 사전 조회·LM·LLM 호출 코드 경로가 없다 |
| 애매한 소리를 강제 분류하지 않음 | 모든 음소에 `status ∈ {confident, uncertain, unmappable}`. 정렬 결과에도 `uncertain` 유형 |
| 근거 없는 값 금지 | 지원 안 하거나 검증 안 된 필드는 `null` + `nullReason` |
| 목표는 비교 단계에서만 | 데이터 흐름이 단방향(§6). 목표 발음은 `compare` 단계에서 처음 들어온다 |

### 4.2 💡 추천: "Adapter + 다중 모델 병렬 + 증거 분리" 구조

```
             ┌───────────── 목표 없음 ─────────────┐   ┌──── 목표 필요 ────┐
 audio ─▶ [1 Preprocessor] ─▶ [2 Recognition Engine] ─▶ [3 Normalizer] ─▶ [5 Alignment] ─▶ [6 Analysis]
                                  │  ├ Adapter A                        ▲
                                  │  ├ Adapter B                        │
                                  │  ├ Adapter C/D                [4 Target Pronunciation Generator]
                                  │  └ Baseline(Zipformer)              ▲
                                  ▼                                  target text
                           RawRecognition[] (불변, 저장)
```

**선정 근거**
1. **모델을 미리 정하지 않는다는 요구**에는 Adapter 구조가 맞다. 실험 결과에 따라 운영 모델 하나만 켤 수도 있고 둘을 같이 돌릴 수도 있다.
2. **기존 앱 연동 비용이 가장 적다.** 기존 `Recognizer` 인터페이스와 워커 대기열을 그대로 쓰고, 결과 JSON에 필드만 추가한다.
3. **모델 간 판단 차이**를 1급 데이터로 남긴다. 두 모델이 다르게 들은 음소는 그 자체로 불확실성의 좋은 신호다 ⚠️(효과는 실험으로 확인).
4. 목표 조건부 로직(§2.2)을 없애지 않고 **"증거" 층으로 격리**한다. 원칙도 지키고, 기존에 해 둔 작업도 버리지 않는다.

### 4.3 API 서버 위치 — 기존 스택 우선

- ✅ 기존 공개 API는 NestJS(`/api/*`, JWT)이고, 분석은 Redis 대기열의 Python 워커가 맡는다.
- 💡 제안:
  - **FastAPI는 내부 서비스**(`analyzer/phonetic_api`)로 둔다. PoC·벤치마크·동기 인식에 쓰고, 외부에 직접 열지 않는다.
  - 앱 사용자 요청은 기존처럼 **NestJS → (동기: FastAPI 프록시 / 비동기: Redis 워커)** 로 흐른다. 인증·동의·암호화 저장 로직을 다시 만들 필요가 없다.
  - 워커와 FastAPI는 같은 `phonetic` 패키지를 import한다. 로직은 하나만 둔다.

---

## 5. 폴더 및 모듈 구조 (💡 제안)

```
analyzer/
├─ malang_analyzer/          # 기존 — Phase 6 전까지 수정하지 않음
├─ phonetic/                 # 새 엔진 (기존 패키지에 의존하지 않음. pronounce.py는 복사가 아닌 import로 재사용)
│  ├─ schemas.py             # Pydantic: AudioClip, RawRecognition, PhoneToken, NormalizedPhone, AlignmentOp …
│  ├─ preprocess/
│  │  ├─ load.py             # WAV/M4A/WebM/OGG → float32 (ffmpeg, 기존 script.decode_any 재사용)
│  │  ├─ resample.py         # 고품질 리샘플(soxr 또는 polyphase) → 16kHz mono, 원본 SR 기록
│  │  ├─ quality.py          # 기존 audio.quality 이관 + 대역 에너지(4–8kHz) 검사
│  │  └─ fricative_guard.py  # 전처리 전후 고역 에너지 비교 → 손실 경고
│  ├─ recognizers/
│  │  ├─ base.py             # RecognizerAdapter(ABC): name, version, inventory, capabilities, recognize(clip)
│  │  ├─ w2v2_ctc.py         # Wav2Vec2 CTC 공통(A, C) — greedy, frame top-K, logits 덤프
│  │  ├─ slplab_ko.py        # A 설정·vocab 해석
│  │  ├─ espeak_xlsr.py      # C 설정
│  │  ├─ allosaurus.py       # B — 원본 패키지 경로 + 기존 numpy 경로(회귀 비교용)
│  │  ├─ zipa.py             # D
│  │  └─ zipformer_asr.py    # 기준선(기존 SherpaRecognizer 래핑)
│  ├─ normalize/
│  │  ├─ inventory.py        # 내부 표준 음소 목록(한국어 + 확장 IPA) · 조음 자질표
│  │  ├─ maps/               # 모델별 매핑표 (YAML, 사람이 검토하는 데이터)
│  │  │  ├─ slplab_jamo.yaml
│  │  │  ├─ allosaurus_ipa.yaml
│  │  │  └─ espeak_ipa.yaml
│  │  ├─ syllabify.py        # 음소열 → 초/중/종 위치 추정 (불확실하면 표시)
│  │  └─ hangul_render.py    # 표시용 한글 조합 (조합 불가 시 자모·IPA 그대로)
│  ├─ target/
│  │  ├─ generator.py        # pronounce.standard_pronunciation + 검토 고정본 우선
│  │  └─ variants.py         # 허용 변이(ㅐ/ㅔ, ㅢ, 모음 사이 ㅎ 약화 …) → 격자(lattice)로 표현
│  ├─ align/
│  │  ├─ aligner.py          # 가중 편집거리 / 변이 격자 정렬
│  │  ├─ costs.py            # 조음 자질 거리 기반 대치 비용
│  │  └─ uncertainty.py      # 불확실 판정 규칙 (임계값은 설정 파일, 보정 데이터로 결정)
│  ├─ analysis/
│  │  ├─ error_types.py      # 대치 세부 유형: 조음위치·방법·발성(평/격/경)·비음성 …
│  │  ├─ model_diff.py       # 모델 간 판단 차이 기록
│  │  ├─ profile.py          # 사용자별 취약 음소 누적
│  │  ├─ acoustic/           # 확장 지점: hiss(기존), VOT, 비음성, 포먼트 …
│  │  └─ content_link.py     # 취약 음소 → 기존 레슨(/api/sounds/{symbol}) 매핑
│  └─ evidence/
│     └─ target_conditioned.py  # (선택) rival/GOP 강제정렬 — 인식 결과를 바꾸지 않는 보조 증거
├─ phonetic_api/             # FastAPI 내부 서비스
│  ├─ main.py
│  └─ routes/{phoneme,pronunciation,models,health}.py
├─ bench/                    # PoC·비교 실험 (앱과 독립 실행)
│  ├─ manifest.schema.json   # 녹음 ↔ 사람 전사 ↔ 메타데이터
│  ├─ run.py                 # 같은 파일을 모든 Adapter에 입력
│  ├─ metrics.py             # PER, 음소별 P/R/F1, S/D/I 감지, 오검출률, 불확실 비율, 지연·메모리
│  └─ report.py              # HTML/CSV 비교 리포트
└─ tests/phonetic/
```

---

## 6. 데이터 흐름

### 6.1 recognize (목표 없음)
```
① 업로드(WAV/M4A/WebM) → load → 원본 SR·채널·길이 기록
② resample 16k mono (고품질) → quality 검사 → fricative_guard
   └ 실패: status=ISSUE, issue 코드 반환, 인식하지 않음 (결과 생성 금지)
③ 요청한 모델마다 Adapter.recognize(clip) → RawRecognition (불변)
   · rawTokens / frame top-K / timestamps(지원 시) / logits 경로(옵션) / modelScore
④ Normalizer: 모델 기호 → 내부 음소(IPA + 위치) — 매핑표에 없으면 unmappable로 원본 보존
⑤ hangul_render: 표시용 한글 추정 (조합 불가 부분은 자모/IPA 그대로, approx 표시)
⑥ 응답: raw(모델별) + normalized(모델별) + modelAgreement(여러 모델일 때)
```

### 6.2 compare / analyze (목표 사용 — 여기서 처음 등장)
```
⑦ Target Generator: 목표 텍스트 → 표준 발음 → 내부 음소열 + 허용 변이 격자
⑧ Aligner: 목표 격자 ↔ ④의 정규화 음소열 → match / sub / del / ins / allowed / uncertain
   · uncertain: 모델 확률 낮음, top1–top2 차이 작음, 모델 간 불일치, unmappable, 너무 짧은 구간, 음향 검사와 충돌
   · 마찰음(ㅅ·ㅆ·ㅈ·ㅊ·ㅎ)은 인식 결과와 음향 측정(쉬익 미터·4–8kHz 대역)이 모두 맞아야 match (§3.7-③)
⑨ (선택) evidence.target_conditioned: GOP·짝 비교 — 결과는 별도 필드, ⑧을 덮어쓰지 않음
⑩ Analysis: 오류 유형 세분화 → 사용자 프로파일 누적 → 추천 연습 음소 → 기존 레슨 링크
```

### 6.2.1 💡 불확실성 판정식 (초안 — 임계값은 보정 데이터로 정함)

정렬된 실제 음소 하나(구간 프레임 F)마다 아래 신호를 계산한다. **하나라도 걸리면 `uncertain`** 으로 두고, 걸린 신호를 모두 `uncertainReasons`에 남긴다.

| 신호 | 계산 | 초기값(가설) | 근거 |
|---|---|---|---|
| `low_posterior` | 구간 평균 top-1 사후확률 p̄₁ < τ₁ | τ₁ = 0.5 | CTC 출력 |
| `low_margin` | 평균(p₁ − p₂) < τ₂ | τ₂ = 0.2 | top-K |
| `model_disagree` | 2개 이상 모델의 정규화 음소가 서로 다름 | — | 다중 Adapter |
| `too_short` | 구간 < 30ms 또는 기존 음절 길이 < 0.07초 | 기존 값 유지 | 기존 `pipeline.py` |
| `acoustic_conflict` | 음향 측정과 인식 결과가 반대 (예: ㅅ인데 4kHz 이상 에너지 부족) | 기존 `HISS_*` | 기존 `acoustic_checks` |
| `unmappable` | 매핑표에 없는 IPA | — | Normalizer |
| `poor_audio` | 구간 SNR < 10dB | 기존 `noisy` 기준 | 기존 `quality` |

- τ₁·τ₂는 S2 정답 세트에서 정한다. 목표는 **"`uncertain`이 아닌 판정의 정확도 ≥ 사람 간 일치도"** 를 만족하면서 `uncertain` 비율을 가장 낮게 하는 값이다. 처음부터 숫자를 확정하지 않는다.
- 사후확률은 보정 전이라 과신할 수 있다(R7). 그래서 처음에는 판정식에만 쓰고, 화면에는 신뢰도 숫자를 보여 주지 않는다.

### 6.3 저장
- `Attempt.result.phonetic = { schemaVersion, recognize, compare, analysis }`
- 기존 필드(`heard`, `phonemes`, `soundVerdicts`)는 Phase 6 전환 기간에 **그대로 유지**한다. 프런트는 새 필드가 있을 때만 쓴다.
- logits 원본은 크기가 크다. 연구 동의가 있을 때만 암호화 저장소에 보관한다 💡.

---

## 7. API 명세 (초안)

공통 규칙:
- 내부 FastAPI 기준이다. 외부에는 NestJS가 같은 경로를 `/api/...`로 프록시한다(JWT·동의 확인).
- 시간 단위는 초(float), 확률은 0–1이다.
- **모델이 지원하지 않거나 검증되지 않은 값은 `null` + `nullReason`.**

### 7.1 `POST /api/phoneme/recognize` — 목표 단어 없이 실행
요청 `multipart/form-data`

| 필드 | 필수 | 설명 |
|---|---|---|
| `audio` | ✅ | WAV/M4A/WebM/OGG, 최대 10MB(기존과 동일) |
| `models` | | 쉼표 구분 모델 ID. 기본값은 운영 설정 |
| `inventoryMode` | | `korean` \| `full_ipa` (지원 모델만, 나머지는 무시하고 `appliedMode` 표기) |
| `topK` | | 1–10, 기본 5 |
| `returnLogits` | | 기본 false. true면 파일 키만 반환(본문에 넣지 않음) |

> **`target`, `text`, `word` 필드는 받지 않는다.** 들어오면 400 `TARGET_NOT_ALLOWED`.

응답 `200`
```jsonc
{
  "requestId": "…",
  "audio": { "originalSampleRate": 48000, "sampleRate": 16000, "durationSec": 1.42,
             "quality": { "ok": true, "issue": null, "snrDb": 24.1, "highBandEnergyRatio": 0.18 } },
  "results": [
    {
      "model": { "id": "slplab-w2v2-ko-phoneme", "version": "hf:<commit-sha>", "inventory": "ko_jamo_82",
                 "capabilities": { "timestamps": true, "topK": true, "fullIpa": false } },
      "raw": {                                        // ← 모델 원본, 후처리 없음
        "tokens": ["ㅌ","ㅏ","ㄱ","ㅘ"],
        "frames": { "stepSec": 0.02, "topK": "s3://…/frames.json" },  // 크면 참조로
        "logitsRef": null,
        "decoding": "ctc_greedy", "externalLm": false
      },
      "normalized": {
        "phones": [
          { "i":0, "ipa":"tʰ", "jamo":"ㅌ", "pos":"onset", "start":0.21, "end":0.29,
            "candidates":[{"ipa":"tʰ","p":0.71},{"ipa":"t","p":0.18},{"ipa":"s","p":0.06}],
            "modelScore":0.71, "calibratedConfidence":null, "nullReason":{"calibratedConfidence":"not_calibrated"},
            "status":"confident" }
        ],
        "hangulEstimate": { "text": "타과", "approximate": false, "unrenderable": [] },
        "unmappable": []
      }
    }
  ],
  "modelAgreement": { "comparedModels": ["…","…"], "disagreeIdx": [0] }   // 모델 1개면 null
}
```

### 7.2 `POST /api/phoneme/compare` — 이미 나온 인식 결과 ↔ 목표
요청 JSON: `{ "recognitionId" | "phones": [...], "targetText": "사과", "targetPronunciation": null }`
- `targetPronunciation`을 주면 Generator 결과 대신 그 값을 쓴다(검토 고정본).

응답:
```jsonc
{
  "target": { "text":"사과", "pronunciation":"사과", "phones":[…], "variants":[…] },
  "actual": { "phones":[…], "hangulEstimate":"타과" },
  "ops": [
    { "type":"sub", "target":{"jamo":"ㅅ","ipa":"s","pos":"onset","syl":0},
      "actual":{"jamo":"ㅌ","ipa":"tʰ"}, "errorClass":{"place":"same","manner":"fricative→stop","phonation":"lenis→aspirated"},
      "uncertain": false, "uncertainReasons": [] },
    { "type":"match", … }
  ],
  "summary": { "per": 0.25, "S":1, "D":0, "I":0, "uncertain":0 },
  "targetConditionedEvidence": null   // 켰을 때만
}
```

### 7.3 `POST /api/pronunciation/analyze` — recognize + compare + 분석을 한 번에
- 요청: `audio` + `targetText` (+ `itemId`, `targetSounds`)
- **내부적으로는 반드시 recognize(목표 없음) → compare 순서로 실행한다.** 응답에도 두 단계 결과를 분리해서 넣는다.
- 추가 필드:
  - `practiceRecommendations`: `[{ "symbol":"ㅅ", "reason":"repeated_sub", "evidenceCount":5, "lessonId":… }]` — 사용자 누적 데이터가 기준 미만이면 `null` + `insufficient_history`
  - `acoustic`: `{ hiss, … }` (기존 측정 재사용)
- 앱에서는 기존 `POST /api/attempts`(비동기)를 그대로 쓰고, 워커가 이 로직을 실행한다.

### 7.4 `GET /api/models`
```jsonc
[{ "id":"allosaurus-uni2005", "version":"…", "license":"GPL-3.0", "inventoryModes":["korean","full_ipa"],
   "capabilities":{…}, "status":"experimental|production|disabled", "benchmarkRef":"bench/reports/2026-12-xx" }]
```
라이선스를 확인하지 못한 모델은 `"license": null, "status": "experimental"`로 둔다(운영 사용 금지).

### 7.5 `GET /api/health`
모델별 로딩 상태, 버전, 마지막 추론 지연(p50/p95), 메모리 사용량.

---

## 8. 테스트 계획 및 성공 기준

### 8.1 평가용 정답 데이터 (가장 먼저 만들 것)

**정답은 목표 단어가 아니라 "사람이 전사한 실제 발음"이다.**

| 세트 | 내용 | 정답 만드는 법 |
|---|---|---|
| S0 스모크 | 모델별 예제 음성 + 직접 녹음 정상 발화 몇십 개 | 정상 발음 확인만 |
| S1 지시 오류 세트 | 비장애 화자가 정해진 오류를 일부러 냄(사과→타과, 수박→후박, 산→사, 사→스하 …). 테스트 유형 10가지(§8.2)를 모두 포함 | **지시문을 정답으로 쓰지 않는다.** 녹음 뒤 2명 이상이 독립적으로 다시 전사한다(화자가 의도대로 못 냈을 수 있음) |
| S2 실제 청각장애인 발화 | 동의를 받은 실사용자 발화 | 언어재활사 1명 이상 + 청자 2명 이상 전사, IPA 협의 전사(narrow) |
| S3 비장애인 대조군 | S2와 같은 문항 | 같은 방식 |
| S4 환경 변형 | S1·S2에 실제 잡음을 SNR 20/10/5dB로 섞고, 다른 기기(폰/노트북 마이크)로 녹음 | 원본 전사 유지 |

- 전사자 간 일치도(전사자끼리의 PER, 음소 단위 Cohen's κ)를 먼저 잰다. **모델 목표치는 사람 간 일치도를 넘을 수 없다.**
- 비단어(타과, 다랑해, 후박)를 일부러 많이 넣는다. 단어 편향을 재는 핵심 장치다.
- 화자 단위로 분할한다. 같은 사람이 학습과 평가에 동시에 들어가지 않게 한다.

### 8.2 테스트 유형 (요청 그대로)
정상 발음 / 자음 대치 / 모음 대치 / 받침 생략 / 음소 첨가 / 된소리·거센소리 구분 / 마찰음 왜곡 / 한글로 표현하기 어려운 발음 / 정상 음운 변동(연음·비음화 등을 오류로 잡지 않는지) / 녹음 환경·잡음

### 8.3 평가 지표
| 지표 | 정의 메모 |
|---|---|
| PER | 정규화된 내부 음소 기준. 모델마다 음소 목록이 다르므로 **공통 축약 목록**으로도 같이 보고 |
| 음소별 Precision/Recall/F1 | 특히 ㅅ·ㅆ·ㅈ·ㅊ·ㄹ, 평/격/경 계열, 받침 |
| S/D/I 감지 정확도 | 사람 전사에서 나온 오류 이벤트를 기준으로 탐지율·오탐율 |
| **정상 발음 오검출률** | 사람이 정상으로 전사한 음소를 모델이 오류로 본 비율. 사용자 경험에 가장 직접적 |
| **단어 편향률** 💡 | 사람 전사가 비단어인데 모델 출력이 목표 단어(또는 실제 단어)로 바뀐 비율 |
| 불확실 처리 비율 + 불확실 정확도 | `uncertain`으로 둔 것 중 실제로 사람 전사도 애매했거나 모델이 틀렸던 비율 |
| 보정 품질 | ECE(신뢰도 보정 오차) — `calibratedConfidence`를 켜기 전 기준 |
| 추론 시간·메모리 | 운영 서버 사양(ARM CPU, Dockerfile 주석 기준)에서 p50/p95, 최대 RSS |

### 8.4 성공 기준 (💡 제안값 — 실측 전 가설, Phase 4 시작 전 확정)
- **PoC 통과(Phase 3→4):** 모든 Adapter가 같은 manifest로 실행되고 raw/normalized를 저장하며, S1에서 지표 리포트가 자동으로 나온다.
- **모델 선정(Phase 4 종료):** 후보는 아래를 모두 만족해야 한다.
  1. S1·S2에서 기준선(Zipformer) 대비 **단어 편향률이 확실히 낮을 것**(통계적으로 유의)
  2. S2 PER이 기준선보다 낮을 것
  3. 정상 발음 오검출률이 합의한 상한 이하일 것. 상한은 사람 간 불일치율을 기준으로 정한다
  4. 라이선스가 운영 사용에 문제없을 것
  5. 운영 서버에서 단어 1개 응답 p95가 합의한 시간 이하일 것
  6. **무음·잡음·험·마찰음 단독 입력에서 음소를 지어내지 않을 것**(빈 출력 또는 전부 uncertain). v2 실측에서 Allosaurus가 이 조건을 통과하지 못했다(§3.7-③)
- 숫자 목표(예: "PER ≤ x")는 S2의 사람 간 일치도를 잰 뒤에 정한다. 지금 숫자를 박으면 근거 없는 목표가 된다.

**💡 필수 조건을 통과한 후보끼리의 점수 가중치 (초안)**

| 항목 | 가중치 | 이유 |
|---|---|---|
| S2 단어 편향률(낮을수록) | 25% | 제품의 핵심 약속("들린 그대로") |
| S2 정상 발음 오검출률(낮을수록) | 25% | 사용자가 "맞게 했는데 틀렸대"를 겪으면 앱을 떠남 |
| S2 PER | 20% | 전반 정확도 |
| 된소리·거센소리·마찰음 F1 | 15% | 청각장애 발화에서 자주 문제가 되는 대비 |
| 불확실 처리 품질(uncertain 정밀도) | 10% | 강제 분류 금지 원칙 |
| 지연·메모리 | 5% | 필수 조건을 통과하면 차이가 작음 |

### 8.4.1 표본 크기와 통계 (💡 제안)
- 같은 사람의 발화끼리는 서로 닮았으므로, 비교 단위는 **화자**다. 모델 간 PER 차이는 화자 단위 부트스트랩(10,000회)으로 95% 신뢰구간을 낸다. 구간이 0을 포함하면 "차이 없음"으로 본다.
- S1 최소안: 비장애 화자 **10명 이상** × 지시 오류 문항 **60개 이상**(테스트 유형 10가지 × 6개) + 같은 문항의 정상 발음. 대략 1,200개 녹음이다.
- S2 파일럿: 청각장애 화자 **5–10명** × 진단 문항 **30–73개**. 73개는 arXiv 2403.08187의 단어 수를 참고한 숫자다.
  - 화자 5명으로는 신뢰구간이 넓을 것이다. 이 단계에서는 "방향 확인"에만 쓰고, 정식 선정은 화자를 늘린 뒤에 한다.
- 전사자 간 일치도는 S1의 10% 이상에서 잰다(2명 독립 전사).

### 8.5 원칙 준수 자동 테스트
- `RecognizerAdapter.recognize` 시그니처에 목표 관련 인자가 없음을 검사한다(inspect 기반 테스트).
- recognize API에 `targetText`를 보내면 400이 나는지 확인한다.
- `phonetic/recognizers`·`normalize`가 `target`·`pronounce`·사전·LLM 클라이언트를 import하지 않는지 확인한다(import-linter 규칙).
- 같은 녹음을 두 번 넣으면 raw가 같아야 한다(결정성. 드롭아웃 꺼짐 확인).
- 무음·잡음만 있는 입력에서 음소를 "지어내지" 않아야 한다. 빈 결과이거나 uncertain이어야 한다.
- 기존 Allosaurus numpy 경로와 원본 패키지 출력이 일치하는지 회귀 테스트한다.

---

## 9. 예상 기술적 위험

| # | 위험 | 영향 | 대응 |
|---|---|---|---|
| R1 | **학습 라벨이 표준 발음이라 모델이 정답 쪽으로 기움** (A의 겹받침 토큰, C의 eSpeak 라벨) | 핵심 목표 실패 | 비단어 세트로 단어 편향률 측정. 필요하면 실제 발음 라벨로 재학습(§10) |
| R2 | 공개 모델 중 청각장애 발화로 학습한 것이 없음 ⚠️ | 비음화·모음 중앙화·유무성 오류 등에서 성능 저하 | S2로 조기 측정. 미세조정 계획을 Phase 7에서 앞당길 수 있게 준비 |
| R3 | 라이선스: A 미표기, B GPL-3.0, D 미확인 | 출시 불가 또는 소스 공개 의무 | 저자 문의, 법률 검토. 라이선스가 정리되기 전까지 `experimental` |
| R4 | 고역 손실: 브라우저 boxcar 다운샘플, Allosaurus 8kHz | ㅅ·ㅆ·ㅊ 왜곡을 못 봄 | fricative_guard로 측정. 다운샘플러 교체(측정 후), 마찰음은 음향 검사 병행 |
| R5 | CTC 특성: timestamp가 뾰족하고 근사적, 같은 음소 반복(길게 늘인 모음)이 하나로 합쳐짐 | 길이·시점 정보 부정확 | 음소 구간은 "근사"로 표시. 길이 판단은 Praat 측정(기존)과 함께 |
| R6 | 자모 출력의 초/종성 위치가 모호함 | 받침 생략 판단 오류 | syllabify를 규칙 기반으로 하고, 모호하면 uncertain |
| R7 | 확률 과신(softmax overconfidence) | 틀린 판정을 확신으로 표시 | 보정 데이터 전에는 `calibratedConfidence=null`. 온도 스케일링 등은 S2 이후 |
| R8 | IPA↔한국어 매핑의 경계 사례 (ㄹ의 [ɾ]/[l], 평음 유무성 [k]/[g], ㅅ+ㅣ [ɕ], ㅚ·ㅟ 단모음/이중모음) | 정상 변이를 오류로 판단 | 매핑표에 "변이 허용" 표기, 정상 음운 변동 테스트 세트 |
| R9 | 운영 서버(ARM CPU)에서 300M 모델 지연 | 응답 지연 | ONNX 변환 + int8 양자화 후 측정 ⚠️. 안 되면 64M급(ZIPA-small)이나 비동기 처리 유지 |
| R10 | 민감정보: 장애·건강 관련 음성 데이터 | 법적·신뢰 위험 | 별도 동의(기존 research 동의 확장), 연구라면 IRB, 암호화·보관기간(기존 기능) |
| R11 | 사람 전사 자체의 불일치 | 정답이 흔들림 | 다중 전사 + 합의 절차, 불일치 음소는 평가에서 별도 범주로 분리 |

---

## 10. 실제 청각장애인 발음 데이터 확보 및 학습 방안

### 10.1 확보 경로
1. **앱 안에서 수집 (이미 있는 기반 활용)**
   - 연구·모델 개선 동의(별도 선택)를 받은 사용자의 녹음을 쓴다.
   - 기존 **listen-links(비장애 청자 받아쓰기)** 로 "어떻게 들리는지" 라벨을 여러 명에게서 모은다. 앱이 원래 노리던 "사람 귀 기준"과 맞는다.
   - 이것은 **약한 라벨(weak label)** 이다. 다수결·불일치 표시를 거쳐 학습에 쓴다.
2. **전문가 정답 세트(gold)**
   - 언어재활사와 협업해 고정 문항(진단용 단어·음절 목록)을 협의 전사한다.
   - arXiv 2403.08187처럼 "고정 단어 목록 × 많은 화자" 설계를 따른다.
   - 정답 세트는 평가 전용으로 두고 학습에 섞지 않는다.
3. **기관 협력:** 농학교, 청각장애인 단체, 인공와우·보청기 센터, 대학 언어치료학과. 연구 목적이면 IRB를 거친다.
4. **공개 데이터 (사전학습·보조용)**
   - AIHub '영어 원어민의 한국어 발화'(A의 학습 데이터), 구음장애 음성인식 데이터 등이 있다.
   - AIHub 데이터로 학습한 모델은 출처를 밝히면 배포·상업 활용이 가능하지만, 데이터 재가공 배포는 원칙적으로 금지된다(공공데이터포털 안내). 각 데이터셋 이용약관은 따로 확인한다 ⚠️.
   - 청각장애인 발화를 실제 발음대로 전사한 공개 한국어 데이터셋은 이번 조사에서 찾지 못했다 ⚠️.

### 10.2 전사 규약 (💡 제안)
- 두 층으로 전사한다.
  - ① 한국어 음소(자모 + 위치)
  - ② 필요할 때 IPA 세부 표기(비음화 ˜, 탈기식, 성문 ʔ, [ʃ] 등)
- "애매함" 라벨을 허용한다. 강제로 분류하지 않는다는 원칙을 데이터에도 적용한다.
- 전사자는 목표 단어를 **보지 않고** 먼저 전사한다(정답 편향 방지). 그 다음 목표를 보고 2차 검토한다. 기존 listen-links가 "다 답한 뒤 정답 보기"로 이미 이렇게 동작한다 ✅.

### 10.3 학습 방안 (단계적)
1. **선정 모델 그대로 + 보정만:** 불확실 임계값과 신뢰도 보정을 S2로 맞춘다. 재학습은 하지 않는다.
2. **실제 발음 라벨로 미세조정:** XLS-R/Zipformer 계열에 **내부 음소 목록(한국어 + 확장 IPA) CTC 헤드**를 단다.
   - 학습 데이터: L2 데이터 + 구음장애 데이터 + 자체 수집
   - 핵심: 라벨을 표준 발음이 아니라 **실제 들린 발음**으로 쓴다(R1 대응)
3. **화자 적응:** 개인 데이터는 적으므로 처음에는 개인별 보정(임계값·prior)을 쓴다. 충분히 쌓이면 어댑터(LoRA 등)를 적용한다 ⚠️(효과 미검증).
   - 기존 "내 목소리에 맞추기"(포먼트 개인 기준)와 같은 설정 화면을 쓴다.
4. 모든 학습 모델은 S2 정답 세트(학습 미포함 화자)로 평가하고, `GET /api/models`에 벤치마크 리포트 링크를 붙인다.

---

## 11. 단계별 구현 계획

| Phase | 내용 | 산출물 | 종료 조건 |
|---|---|---|---|
| **1. 기존 코드 분석** | 이 문서 §1–2 | PLAN.md | ✅ 완료(이 문서). §2.2 결정 대기 |
| **2. 공개 모델 조사** | **v2에서 일부 완료:** ZIPA 라이선스·기호 목록, Allosaurus 실측, eSpeak 한국어 라벨 문제, 기준선 단어 편향 확인. **남은 것:** slplab 라이선스 문의, A·C·D를 HF 접근 가능한 환경에서 실행(같은 4개 음성 + S0), ZIPA 된소리 표현 확인, 2403.08187 본문·공개 여부 | `docs/model-survey.md` + `analyzer/bench/prelim/` 결과 갱신 | 후보별 "사용 가능/불가/조건부" 결정 |
| **3. 독립 PoC** | `phonetic/` 스켈레톤, Preprocessor(**리샘플러 교체 A/B 포함**), Adapter 4–5개, Normalizer 매핑표, `bench/run.py`, FastAPI recognize·models·health, numpy 포팅 9.5% 차이 원인 규명 | 실행 가능한 벤치 도구 + S0·S1 일부 | 같은 manifest로 전 모델 실행, raw 보존, 원칙 테스트(§8.5) 통과 |
| **4. 비교 검증** | S1 완성, S2 파일럿(소수 화자), 사람 간 일치도 측정, 지표 리포트 | `bench/reports/*`, 성공 기준 확정, 운영 모델 결정 | §8.4 기준 충족 모델 결정(또는 "없음 → 미세조정 우선" 결정) |
| **5. 정렬·오류 분석** | 자질 기반 비용, 변이 격자, uncertain 규칙, 오류 유형 세분화, compare·analyze API | 정렬 엔진 + 테스트 | 정상 음운 변동 세트에서 오검출 없음, S1 S/D/I 감지 리포트 |
| **6. 기존 앱 연동** | 워커에서 `phonetic` 호출, `result.phonetic` 저장, NestJS 프록시, 프런트 표시(기존 UI 유지, 필드 추가만), 기존 로직은 플래그로 병행 → 비교 후 전환 | 기능 플래그 `PHONETIC_ENGINE=on` | 기존 테스트 통과 + 병행 기간 지표 비교 |
| **7. 개인 취약 음소·미세조정** | profile 누적, 추천 연습, 데이터 수집 파이프라인, 미세조정 실험 | 학습 스크립트, 개인화 리포트 | S2 기준 개선 확인 후 배포 |

**지금 바로 사용자가 정해야 할 것**
1. §2.2 목표 조건부 로직(`rival_cross_check`·`phone_cross_check`): 증거 층으로 격리(제안) / 완전 제거 / 현행 유지 중 무엇으로 할지
2. FastAPI를 내부 서비스로 두고 NestJS가 프록시하는 구조(§4.3)에 동의하는지
3. S1(지시 오류 세트) 녹음 화자와 전사자를 누구로 할지(본인·지인·언어재활사)
4. 상업 출시 계획이 있는지. 있으면 ZIPA `ns` 모델(CC BY-NC-SA)은 후보에서 빼고, slplab은 라이선스 답을 받기 전까지 실험용으로만 쓴다
5. A·C·D 실행 환경: 이 작업 환경은 Hugging Face 접속이 막혀 있다. 로컬 PC나 HF 접근이 되는 서버에서 `bench/prelim` 스크립트를 돌릴지 정해야 한다

**Phase 2–4 공수 감(1인 기준, 💡 추정):** Phase 2 남은 일 3–5일 · Phase 3 2–3주 · Phase 4는 데이터 수집 속도에 달림(S1 녹음·전사에 2–4주, S2는 협력 기관 일정에 따라). 모델 코드보다 **녹음·전사 일정이 전체 일정을 결정한다.**

---

## 부록 A. 내부 음소 표기 초안 (💡, 매핑표의 출발점)

| 자모 | 위치 | IPA(대표) | 비고 |
|---|---|---|---|
| ㄱ/ㅋ/ㄲ | 초성 | k(g) / kʰ / k͈ | 평음 유무성 변이는 허용 |
| ㄷ/ㅌ/ㄸ | 초성 | t(d) / tʰ / t͈ | |
| ㅂ/ㅍ/ㅃ | 초성 | p(b) / pʰ / p͈ | |
| ㅈ/ㅊ/ㅉ | 초성 | tɕ(dʑ) / tɕʰ / t͈ɕ | |
| ㅅ/ㅆ | 초성 | s(ɕ before i,j) / s͈ | [ʃ]는 매핑 없음 → 원본 IPA 보존 + "마찰음 왜곡" 후보 |
| ㅎ | 초성 | h(ɦ, ç, x) | 모음 사이 약화 허용(기존 규칙) |
| ㄴ/ㅁ | 초·종 | n / m | |
| ㄹ | 초성/종성 | ɾ / l | |
| ㅇ | 종성 | ŋ | 초성 ㅇ은 음소 없음 |
| ㄱ/ㄷ/ㅂ | 종성 | k̚ / t̚ / p̚ | |
| ㅏ ㅓ ㅗ ㅜ ㅡ ㅣ ㅔ(ㅐ) | 중성 | a ʌ o u ɯ i e(ɛ) | ㅐ/ㅔ 합류 허용(기존 ALLOWED) |

매핑에 없는 IPA(예: ʔ, ɸ, θ, 비모음)는 `unmappable`로 두고 원본 기호를 그대로 표시한다. 한글 추정치에는 넣지 않거나 `approximate: true`로 표시한다.

## 부록 B. 오류 유형 분류 체계 (💡 Analysis Engine·리포트 공통)

대치(sub)는 조음 자질로 한 번 더 나눈다. 그래야 "ㅅ을 자꾸 틀림"이 아니라 **"마찰을 막아 파열음으로 냄"** 같은 연습 지시로 이어진다.

| 대분류 | 세부 유형 | 예 (목표 → 실제) | 연결할 연습 |
|---|---|---|---|
| 조음 방법 | 마찰 → 파열 (stopping) | 사과 → 타과, 선생님 → 선댕님 | 바람 길게 내기("스—"), 쉬익 미터 |
| | 파열 → 마찰 | 다리 → 사리 | 혀끝 막았다 떼기 |
| | 비음 ↔ 구강음 | 나비 → 다비 / 바다 → 마다 | 코 울림 확인 |
| | 유음 오류 | 라면 → 나면 | ㄹ 혀 튕기기 |
| 조음 위치 | 전방화·후방화 | 고기 → 도기 / 두부 → 구부 | 입모양·혀 위치 그림(기존 콘텐츠) |
| | 성문음화 | 사 → 하, 수박 → 후박 | 혀끝 위치 잡기 |
| 발성 유형 | 평 ↔ 격 ↔ 경 | 사랑해 → 다랑해(마찰→파열 + 평음), 고 → 코/꼬 | 숨 세기(종이 흔들기 등 기존 콘텐츠) |
| 모음 | 중앙화·혼동 | 오 → 어, 이 → 으 | 모음 지도(VowelMap, 기존) |
| 음절 구조 | 받침 생략 | 산 → 사, 학교 → 하교 | 끝소리 연습(기존 endclear) |
| | 첨가(모음 삽입 등) | 사 → 스하 | 한 번에 짧게 내기 |
| 운율·음질 | 과대비성, 길이 이상 | (음향 측정 기반) | 기존 forward/timing 연습 |

- **정상 음운 변동**(연음, 비음화, 경음화 등 표준발음법 결과)은 오류가 아니다. Target Generator의 변이 격자에서 `allowed`로 처리한다.
- 한 대치가 여러 자질에 걸치면(예: ㅅ → ㅌ = 방법 + 발성) 모두 기록한다. 연습 추천 우선순위는 사용자별 누적 빈도로 정한다.

## 부록 C. 예비 실측 재현

v2 실측에 쓴 스크립트와 결과 JSON을 `analyzer/bench/prelim/`에 둔다.

| 파일 | 내용 |
|---|---|
| `exp_models.py` / `models.json` | Allosaurus·Zipformer 실행 결과, timestamp·top-K 예시, RTF, 메모리 |
| `exp_more.py` / `more.json` | 정상 낭독 근사 PER, SNR 20/10/5dB 잡음 내성, 지어내기 검사 |
| `exp_signal.py` / `signal.json` | boxcar 다운샘플 주파수 응답, 고역 에너지 비율, numpy 포팅 회귀 |

필요한 것: `pip install allosaurus sherpa-onnx==2.0.1 soundfile scipy torch`, sherpa-onnx Zipformer 한국어 모델(test_wavs 포함), `python -m allosaurus.bin.download_model -m uni2005`, 이 저장소의 `analyzer/`(경로는 스크립트 상단에서 수정).

## 부록 D. 출처
- slplab 모델 카드·vocab: huggingface.co/slplab/wav2vec2-XLSR-300m_KoreanPhonene_spoken_by_foreigners
- Allosaurus: github.com/xinjli/allosaurus
- Ahn et al., arXiv:2403.08187
- Xu, Baevski, Auli, "Simple and Effective Zero-shot Cross-lingual Phoneme Recognition" (arXiv:2109.11680); huggingface.co/facebook/wav2vec2-xlsr-53-espeak-cv-ft
- Zhu et al., "ZIPA: A family of efficient models for multilingual phone recognition", ACL 2025 (arXiv:2505.23170); github.com/lingjzhu/zipa (README 라이선스 표, LICENSE, `ipa_simplified/unigram_127.vocab`)
- sherpa-onnx Zipformer 한국어 모델·test_wavs: github.com/k2-fsa/sherpa-onnx releases (`sherpa-onnx-zipformer-korean-2024-06-24`)
- eSpeak NG 1.51 한국어 변환 결과: 이 작업 환경에서 직접 실행
- 기존 코드: `analyzer/malang_analyzer/*`, `docs/architecture.md`, `docs/requirements.md`, `docs/api-specification.md`, `frontend/src/utils/audio.ts`
