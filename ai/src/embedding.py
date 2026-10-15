"""질의 시점 임베딩. 모델은 프로세스당 한 번만 올린다. 판례 쪽 임베딩은 scripts/embed_chunks.py."""

from __future__ import annotations

import os
import threading

MODEL = "BAAI/bge-m3"
MAX_LENGTH = 512            # 질의는 짧다

_model = None
_lock = threading.Lock()


def _device() -> str:
    from dotenv import load_dotenv
    load_dotenv()
    return os.environ.get("DEVICE", "cuda")


def get_model():
    global _model
    with _lock:
        if _model is None:
            import torch
            from sentence_transformers import SentenceTransformer

            device = _device()
            if device == "cuda" and not torch.cuda.is_available():
                raise RuntimeError("DEVICE=cuda 인데 CUDA를 쓸 수 없다.")
            dtype = torch.float16 if device == "cuda" else torch.float32
            _model = SentenceTransformer(MODEL, device=device, model_kwargs={"torch_dtype": dtype})
            _model.max_seq_length = MAX_LENGTH
        return _model


def embed_query(text: str) -> list[float]:
    """정규화된 1024차원 벡터. 판례 임베딩과 같은 설정(무접두사, 코사인)을 쓴다."""
    import numpy as np

    v = np.asarray(get_model().encode([text], convert_to_numpy=True, show_progress_bar=False),
                   dtype=np.float32)[0]
    v /= max(float(np.linalg.norm(v)), 1e-12)
    return v.tolist()


def to_vector_literal(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in v) + "]"
