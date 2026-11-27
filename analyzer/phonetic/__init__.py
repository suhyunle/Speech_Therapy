"""말랑말랑 음소 인식 엔진 (PLAN.md §4–7).

흐름은 한 방향이다:
    audio → preprocess → recognizers(목표 없음) → normalize → [목표가 있을 때만] target → align → analysis

규칙
- recognizers/normalize 는 목표 단어·표준발음 엔진·사전·LLM 을 import 하지 않는다 (tests/phonetic/test_principles.py 가 검사).
- 모델 원본 출력(RawRecognition)은 바꾸지 않고 그대로 돌려준다.
- 모델이 주지 않거나 검증되지 않은 값은 None + 이유.
"""

SCHEMA_VERSION = "phonetic/1"
