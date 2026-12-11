"""
Citation Gate 2단계용 NLI 분류기를 한국어 NLI 데이터(KLUE-NLI)로 이어서 학습한다.

기본 출발점은 consistency.py 의 기본 모델(다국어 mDeBERTa NLI)이다. 학습 없이 쓰면 한국어 판결문의 부정 표현을
모순으로 잘못 보는 문제가 있어(consistency.py 머리말), 한국어 문장 쌍으로 다시 맞춘다.
KLUE-NLI 는 일반 문장이라 이것만으로 법률 문장 문제가 풀린다는 보장은 없다. 그 확인이 이 학습의 목적이다.

    python -m ai.scripts.train_nli --limit 512 --epochs 1      # 먼저 소량으로 확인
    python -m ai.scripts.train_nli                             # 전체 (GTX 1660 Ti 기준 약 1시간 예상)

결과: ai/models/nli-klue-v1/ (git 제외). 쓰려면 CONSISTENCY_MODEL=ai/models/nli-klue-v1
데이터: KLUE-NLI (klue/klue, nli) — CC BY-SA 4.0
"""

from __future__ import annotations

import argparse
import math
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.src.consistency import MODEL as BASE         # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "models" / "nli-klue-v1"
KLUE_LABELS = ["entailment", "neutral", "contradiction"]   # KLUE-NLI label 0,1,2


def load_klue(limit: int, seed: int):
    from datasets import load_dataset

    ds = load_dataset("klue/klue", "nli")
    train = list(zip(ds["train"]["premise"], ds["train"]["hypothesis"], ds["train"]["label"]))
    dev = list(zip(ds["validation"]["premise"], ds["validation"]["hypothesis"], ds["validation"]["label"]))
    random.Random(seed).shuffle(train)
    if limit:
        train, dev = train[:limit], dev[:max(64, limit // 4)]
    return train, dev


def batches(rows, size):
    for i in range(0, len(rows), size):
        yield rows[i:i + size]


def encode(tok, rows, max_len, device, keep_types):
    enc = tok([p for p, _, _ in rows], [h for _, h, _ in rows], truncation=True,
              max_length=max_len, padding=True, return_tensors="pt").to(device)
    if not keep_types:
        enc.pop("token_type_ids", None)
    return enc


def evaluate(tok, mdl, rows, label_map, args, device, keep_types) -> float:
    mdl.eval()
    hit = 0
    with torch.no_grad():
        for b in batches(rows, args.batch_size * 2):
            pred = mdl(**encode(tok, b, args.max_len, device, keep_types)).logits.argmax(-1).cpu().numpy()
            gold = np.array([label_map[KLUE_LABELS[y]] for _, _, y in b])
            hit += int((pred == gold).sum())
    mdl.train()
    return hit / len(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--max-len", type=int, default=256)
    ap.add_argument("--limit", type=int, default=0, help="학습 데이터 수 제한 (시험용)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()

    from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(args.base)
    # 최신 transformers 는 체크포인트에 저장된 정밀도(이 모델은 float16)로 불러온다. 그대로 학습하면 두 번째 단계에서 손실이 nan 이 된다.
    mdl = AutoModelForSequenceClassification.from_pretrained(args.base, torch_dtype=torch.float32).to(device)
    keep_types = getattr(mdl.config, "type_vocab_size", 2) >= 2
    # 모델의 라벨 순서가 KLUE 와 다를 수 있어 이름으로 맞춘다
    names = {i: l.lower() for i, l in mdl.config.id2label.items()}
    label_map = {k: next(i for i, n in names.items() if n.startswith(k[:5])) for k in KLUE_LABELS}

    train, dev = load_klue(args.limit, args.seed)
    print(f"base={args.base}  train={len(train)}  dev={len(dev)}  device={device}", flush=True)
    print(f"학습 전 dev 정확도: {evaluate(tok, mdl, dev, label_map, args, device, keep_types):.4f}", flush=True)

    opt = torch.optim.AdamW(mdl.parameters(), lr=args.lr, weight_decay=0.01)
    steps = args.epochs * math.ceil(len(train) / args.batch_size)
    sched = get_linear_schedule_with_warmup(opt, int(0.06 * steps), steps)
    mdl.train()
    t0, step = time.time(), 0
    for ep in range(args.epochs):
        random.Random(args.seed + ep).shuffle(train)
        for b in batches(train, args.batch_size):
            enc = encode(tok, b, args.max_len, device, keep_types)
            y = torch.tensor([label_map[KLUE_LABELS[l]] for _, _, l in b], device=device)
            loss = torch.nn.functional.cross_entropy(mdl(**enc).logits, y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(mdl.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            step += 1
            if step % 200 == 0 or step == steps:
                el = time.time() - t0
                print(f"  {step}/{steps}  loss {loss.item():.3f}  {el / 60:.1f}분 경과, "
                      f"남은 시간 약 {el / step * (steps - step) / 60:.1f}분", flush=True)
        print(f"epoch {ep + 1} dev 정확도: {evaluate(tok, mdl, dev, label_map, args, device, keep_types):.4f}", flush=True)

    args.out.mkdir(parents=True, exist_ok=True)
    mdl.save_pretrained(args.out)
    tok.save_pretrained(args.out)
    print(f"→ {args.out}  ({(time.time() - t0) / 60:.1f}분)", flush=True)


if __name__ == "__main__":
    main()
