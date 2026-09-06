# AI / RAG 파이프라인

담당: 최준화

## 범위

- 판례 데이터 청킹 전략, 임베딩
- 하이브리드 검색 (BM25 + 벡터 → RRF 결합) + 리랭커
- 프롬프트 설계 (근거 강제, 구조화 출력)
- Citation Gate **알고리즘 설계** (구현은 backend)
- 골든셋 구축 및 평가 실험 (ablation)

## 폴더

```
ai/
├─ src/       파이프라인 코드 (backend가 import)
├─ eval/      골든셋, 평가 스크립트, 지표 리포트
└─ scripts/   데이터 수집·전처리·임베딩 배치
```

## 세팅

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r ai/requirements.txt
```

GPU 사용 시 `.env`에서 `DEVICE=cuda`.

## 모델

| 용도 | 모델 | 비고 |
|---|---|---|
| 임베딩 | `BAAI/bge-m3` | 한국어 성능 양호, dense+sparse |
| 리랭커 | `BAAI/bge-reranker-v2-m3` | 크로스 인코더, 질의 시 병목 |
| 생성 | 호스티드 LLM API | 로컬 추론 안 함 |

가중치는 최초 실행 시 자동 다운로드된다 (`.gitignore` 처리됨).

## 평가 지표

| 단계 | 지표 | 목표 |
|---|---|---|
| 검색 | Recall@10, MRR@10 | Recall@10 ≥ 0.80 |
| 생성 | Faithfulness | ≥ 0.85 |
| Gate | 검증 정밀도 / 재현율 | 0.95 / 0.90 |
| 종단 | 환각 인용률 | ≤ 0.05 |

파이프라인을 바꿀 때마다 골든셋으로 회귀 평가하고 결과를 `docs/evaluation/`에 기록한다.

## 개발 순서 (walking skeleton)

1. 하드코딩된 판례 3건 → LLM 호출 → 답변 출력 (가짜 파이프라인)
2. 판례 소량 임베딩 → 벡터 검색으로 교체
3. BM25 추가 → RRF 결합
4. 리랭커 추가
5. 골든셋 25건 → 지표 측정 시작
6. 단계별 개선 (청킹 / 프롬프트 / 파라미터)

각 단계에서 **항상 끝에서 끝까지 동작하는 상태**를 유지할 것.
