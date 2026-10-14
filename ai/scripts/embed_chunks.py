"""
case_chunks 임베딩 배치. embedding IS NULL 인 행만 BAAI/bge-m3(1024차원)로 채운다.

실행 (레포 루트에서):
  python -m ai.scripts.embed_chunks --limit 64     # 먼저 소량으로 확인
  python -m ai.scripts.embed_chunks                # 전체
  python -m ai.scripts.embed_chunks --verify       # 적재된 벡터 점검만

재실행해도 이어서 한다. 배치마다 커밋하므로 중간에 끊겨도 거기까지는 보존된다.
load_cases.py 가 청크 내용이 바뀐 행의 embedding을 NULL로 되돌리므로, 청킹을 바꾼 뒤에도
같은 명령으로 바뀐 청크만 다시 채워진다.

설정 (인자 > .env > 기본값)
  DEVICE            cuda | cpu        (기본 cuda. 쓸 수 없으면 조용히 CPU로 가지 않고 종료한다)
  EMBED_DTYPE       fp16 | fp32       (기본 fp32. 이 GPU에서는 fp32가 더 빠르다)
  EMBED_BATCH_SIZE  정수              (기본 16. GPU 메모리가 모자라면 자동으로 절반씩 줄인다)

GTX 16 시리즈는 텐서 코어가 없어 fp16에서 NaN이나 전부 같은 벡터가 나올 수 있다.
시작 전에 샘플 점검을 하고, 문제가 보이면 fp32로 자동 전환한다. 배치마다도 같은 점검을 한다.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src.db import get_dsn          # noqa: E402

MODEL = "BAAI/bge-m3"
DIM = 1024

# 서로 다른 문장이라 벡터가 달라야 한다. 시작 전 점검용.
_PROBE = [
    "직진 신호에 교차로를 지나는데 맞은편에서 좌회전하던 차와 부딪혔습니다.",
    "피고는 원고에게 치료비와 위자료를 지급하라.",
    "자동차손해배상 보장법 제3조에 따른 운행자의 책임",
    "횡단보도를 건너던 보행자를 충격하여 상해를 입힌 경우 업무상 과실",
    "과실상계 비율은 사고 당시 양 당사자의 과실 정도를 비교하여 정한다.",
    "The quick brown fox jumps over the lazy dog.",
    "주차장에서 후진하다가 정차 중인 차량을 추돌하였다.",
    "원심판결을 파기하고 사건을 서울고등법원에 환송한다.",
]

SELECT = ("SELECT id, content FROM case_chunks "
          "WHERE embedding IS NULL AND id > %s ORDER BY id LIMIT %s")
UPDATE = "UPDATE case_chunks SET embedding = %s::vector WHERE id = %s"


def to_vector_literal(v: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in v) + "]"


def row_ok(vecs: np.ndarray) -> np.ndarray:
    """NaN·Inf·영벡터가 아닌 행이면 True."""
    finite = np.isfinite(vecs).all(axis=1)
    norms = np.linalg.norm(np.nan_to_num(vecs), axis=1)
    return finite & (norms > 1e-6)


def degenerate(vecs: np.ndarray) -> bool:
    """서로 다른 텍스트인데 벡터가 사실상 하나로 뭉쳤는지(상수 벡터 증상)."""
    if len(vecs) < 4:
        return False
    v = vecs[row_ok(vecs)]
    if len(v) < 4:
        return False
    v = v / np.linalg.norm(v, axis=1, keepdims=True)
    sims = v @ v.T
    mean_off = (sims.sum() - len(v)) / (len(v) * (len(v) - 1))
    return bool(mean_off > 0.97)


class Embedder:
    def __init__(self, device: str, dtype: str, max_length: int, batch_size: int):
        self.device, self.max_length, self.batch_size = device, max_length, batch_size
        self.model = None
        self.dtype = dtype
        self.load(dtype)

    def load(self, dtype: str) -> None:
        import torch
        from sentence_transformers import SentenceTransformer

        if self.model is not None:
            self.model = None
            if self.device == "cuda":
                torch.cuda.empty_cache()
        td = torch.float16 if dtype == "fp16" else torch.float32
        self.model = SentenceTransformer(MODEL, device=self.device,
                                         model_kwargs={"torch_dtype": td})
        self.model.max_seq_length = self.max_length
        self.dtype = dtype

    def _raw(self, texts: list[str]) -> np.ndarray:
        import torch

        while True:
            try:
                out = self.model.encode(texts, batch_size=self.batch_size,
                                        convert_to_numpy=True, show_progress_bar=False)
                v = np.asarray(out, dtype=np.float32)
                n = np.linalg.norm(v, axis=1, keepdims=True)
                return v / np.where(n > 0, n, 1.0)          # NaN 행은 그대로 NaN
            except torch.cuda.OutOfMemoryError:
                torch.cuda.empty_cache()
                if self.batch_size == 1:
                    raise
                self.batch_size = max(1, self.batch_size // 2)
                print(f"  GPU 메모리 부족 → 배치 크기 {self.batch_size}로 줄여 재시도")

    def encode(self, texts: list[str]) -> tuple[np.ndarray, np.ndarray]:
        """(벡터, 정상 행 마스크). fp16에서 이상이 보이면 fp32로 바꿔 한 번 더 시도한다."""
        v = self._raw(texts)
        distinct = len(set(texts)) == len(texts)
        broken = (not row_ok(v).all()) or (distinct and degenerate(v))
        if broken and self.dtype == "fp16":
            print("  ! fp16 결과에 NaN/상수 벡터 증상 → fp32로 전환해 이 배치부터 다시 계산")
            self.load("fp32")
            v = self._raw(texts)
        return v, row_ok(v)


def preflight(emb: Embedder) -> None:
    v, ok = emb.encode(_PROBE)
    if not ok.all() or degenerate(v):
        sys.exit(f"샘플 점검 실패 (dtype={emb.dtype}). 모델·드라이버 상태를 확인할 것.")
    print(f"샘플 점검 통과 (dtype={emb.dtype}, 차원 {v.shape[1]})")


def verify() -> None:
    import psycopg

    with psycopg.connect(get_dsn()) as conn, conn.cursor() as cur:
        cur.execute("""SELECT count(*), count(embedding),
                              min(vector_norm(embedding)), max(vector_norm(embedding)),
                              count(DISTINCT embedding)
                       FROM case_chunks""")
        total, n_emb, lo, hi, n_dist = cur.fetchone()
    print(f"청크 {total} · 임베딩 {n_emb} · 미임베딩 {total - n_emb}")
    if n_emb:
        print(f"L2 노름 {lo:.4f} ~ {hi:.4f} · 서로 다른 벡터 {n_dist}/{n_emb}")
        if n_dist < n_emb * 0.95:
            print("  ! 같은 벡터가 많다. 상수 벡터 가능성 → --dtype fp32 로 다시 계산할 것")


def main() -> None:
    from dotenv import load_dotenv
    load_dotenv()

    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default=os.environ.get("DEVICE", "cuda"))
    ap.add_argument("--dtype", choices=["fp16", "fp32"],
                    default=os.environ.get("EMBED_DTYPE", "fp32"))
    ap.add_argument("--batch-size", type=int,
                    default=int(os.environ.get("EMBED_BATCH_SIZE", "16")))
    ap.add_argument("--max-length", type=int, default=1024,
                    help="토큰 상한. 이보다 긴 청크는 뒤가 잘린다 (기본 1024)")
    ap.add_argument("--fetch", type=int, default=256, help="DB에서 한 번에 읽는 행 수")
    ap.add_argument("--limit", type=int, default=0, help="이번 실행에서 처리할 최대 행 수")
    ap.add_argument("--verify", action="store_true", help="적재된 벡터만 점검하고 종료")
    args = ap.parse_args()

    if args.verify:
        return verify()

    import psycopg
    import torch

    if args.device == "cuda" and not torch.cuda.is_available():
        sys.exit("DEVICE=cuda 인데 CUDA를 쓸 수 없다. 드라이버·샌드박스를 확인하거나 --device cpu 로 실행할 것.")

    with psycopg.connect(get_dsn()) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM case_chunks WHERE embedding IS NULL")
        todo = cur.fetchone()[0]
        if not todo:
            print("채울 행이 없다.")
            return verify()
        target = min(todo, args.limit) if args.limit else todo
        print(f"미임베딩 {todo}개 중 {target}개 처리 · {args.device}/{args.dtype} · "
              f"batch {args.batch_size} · max_length {args.max_length}")

        emb = Embedder(args.device, args.dtype, args.max_length, args.batch_size)
        preflight(emb)

        done, skipped, last_id, t0 = 0, [], 0, time.time()
        while done + len(skipped) < target:
            want = min(args.fetch, target - done - len(skipped))
            cur.execute(SELECT, (last_id, want))
            rows = cur.fetchall()
            if not rows:
                break
            ids, texts = [r[0] for r in rows], [r[1] for r in rows]
            vecs, ok = emb.encode(texts)
            cur.executemany(UPDATE, [(to_vector_literal(v), i)
                                     for i, v, good in zip(ids, vecs, ok) if good])
            conn.commit()
            skipped += [i for i, good in zip(ids, ok) if not good]
            done += int(ok.sum())
            last_id = ids[-1]
            rate = done / max(time.time() - t0, 1e-9)
            eta = (target - done - len(skipped)) / rate if rate else 0
            print(f"  {done}/{target}  {rate:.1f}행/초  남은 시간 약 {eta/60:.1f}분  [{emb.dtype}]")

    if skipped:
        print(f"! 정상 벡터가 안 나와 건너뜬 청크 {len(skipped)}개 (id): {skipped[:20]}")
    print(f"완료: {done}개 · {time.time() - t0:.0f}초 · 최종 dtype={emb.dtype}")
    verify()


if __name__ == "__main__":
    main()
