"""
크로스 인코더 리랭커 (BAAI/bge-reranker-v2-m3).

RRF 후보를 (질의, 청크) 쌍으로 직접 채점해 순서를 다시 정한다. 정확도는 올라가지만
질의 지연의 대부분을 차지하므로, 후보 수(max_candidates)로 지연을 조절한다.
시간이 부족하면 이 단계를 가장 먼저 뺀다 (ai/README.md). 빼도 나머지 파이프라인은 그대로 동작한다.

기본은 fp32다. GTX 1660 Ti(텐서 코어 없음)에서는 fp16이 10쌍에 4.6초, fp32가 1.05초였다.
RERANK_DTYPE=fp16 으로 바꿀 수 있고, fp16에서 NaN이 나면 fp32로 바꿔 한 번 더 계산한다.
"""

from __future__ import annotations

import os
import threading

import numpy as np

from .retrieval import Hit, group_by_case

MODEL = "BAAI/bge-reranker-v2-m3"
MAX_LENGTH = 512

_model = None
_dtype = os.environ.get("RERANK_DTYPE", "fp32")   # GTX 16 시리즈는 fp16이 fp32보다 느리다(실측 4.4배)
_lock = threading.Lock()


def _load(dtype: str):
    import torch
    from sentence_transformers import CrossEncoder

    from .embedding import _device

    device = _device()
    td = torch.float16 if (dtype == "fp16" and device == "cuda") else torch.float32
    return CrossEncoder(MODEL, device=device, max_length=MAX_LENGTH, model_kwargs={"torch_dtype": td})


def _get():
    global _model
    with _lock:
        if _model is None:
            _model = _load(_dtype)
        return _model


def _scores(query: str, hits: list[Hit], batch_size: int) -> np.ndarray:
    pairs = [(query, h.content) for h in hits]
    return np.asarray(_get().predict(pairs, batch_size=batch_size, show_progress_bar=False),
                      dtype=np.float32)


def rerank(query_text: str, hits: list[Hit], *, top_k: int = 5,
           max_candidates: int = 30, batch_size: int = 16) -> list[Hit]:
    """RRF 순서의 hits 앞쪽 max_candidates개를 재채점해 판례(case)당 한 건씩 top_k를 돌려준다."""
    global _model, _dtype
    cands = hits[:max_candidates]
    if not cands:
        return []
    s = _scores(query_text, cands, batch_size)
    if not np.isfinite(s).all() and _dtype == "fp16":
        print("  ! 리랭커 fp16 결과에 NaN → fp32로 전환")
        with _lock:
            _model, _dtype = None, "fp32"
        s = _scores(query_text, cands, batch_size)
    for h, v in zip(cands, s):
        h.rerank = float(v)
    ranked = sorted(cands, key=lambda h: h.rerank, reverse=True)
    return group_by_case(ranked)[:top_k]
