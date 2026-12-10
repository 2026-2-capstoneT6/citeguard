"""
Citation Gate 2단계 분류기 실험 (Runpod 에서 실행). LLM 호출 없음.

질문 두 가지
  1) 지금 쓰는 작은 모델(mDeBERTa base) 대신 큰 모델(XLM-R large)을 쓰면 뜻을 뒤집은 인용을 더 잘 잡는가
  2) 판결요지로 만든 법률 문장 쌍으로 학습시키면 나아지는가 (일반 한국어 KLUE-NLI 학습은 효과가 없었다)

평가는 서비스와 같은 규칙으로 한다: 전제(판결요지 조각 + 판결 이유 조각) 중 하나라도 뒷받침 확률이 기준 이상이면 '확인됨',
아니면 모순 확률이 0.5 이상인 전제가 있으면 '모순', 그 밖은 '판단 보류'.

    python exp_nli_legal.py --train train.jsonl --eval eval.json --out results.json [--save-dir out]

입력은 홈서버에서 만든다 (학습: 판결요지-주장 쌍 786개, 평가 픽스처에 쓴 판례는 제외 / 평가: 왜곡 쌍 20개 두 세트의 전제 포함).
"""

from __future__ import annotations

import argparse
import json
import random
import time

import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

MODELS = {
    "mdeberta-base (현재)": ("MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7", 2e-5),
    "xlmr-large": ("joeddav/xlm-roberta-large-xnli", 1e-5),
}
MAX_LEN = 512
LABELS = ("entailment", "neutral", "contradiction")


def load(name: str):
    tok = AutoTokenizer.from_pretrained(name)
    mdl = AutoModelForSequenceClassification.from_pretrained(name, torch_dtype=torch.float32).cuda()   # fp16 으로 읽히면 loss 가 nan
    idx = {v.lower(): k for k, v in mdl.config.id2label.items()}
    return tok, mdl, idx


def encode(tok, mdl, prem, hyp):
    enc = tok(prem, hyp, truncation="only_first", max_length=MAX_LEN, padding=True, return_tensors="pt").to("cuda")
    if getattr(mdl.config, "type_vocab_size", 2) < 2:
        enc.pop("token_type_ids", None)
    return enc


@torch.no_grad()
def probs(tok, mdl, idx, pairs, bs=32):
    mdl.eval()
    out = []
    for i in range(0, len(pairs), bs):
        b = pairs[i:i + bs]
        p = torch.softmax(mdl(**encode(tok, mdl, [x for x, _ in b], [y for _, y in b])).logits.float(), -1).cpu().numpy()
        out.append(p[:, [idx[l] for l in LABELS]])
    return np.concatenate(out)


def gate_eval(tok, mdl, idx, rows) -> dict:
    flat = [(p, r["claim"]) for r in rows for p in r["premises"]]
    P, k, res = probs(tok, mdl, idx, flat), 0, {}
    scored = []
    for r in rows:
        p = P[k:k + len(r["premises"])]; k += len(r["premises"])
        scored.append((r, float(p[:, 0].max()), float(p[:, 2].max())))
    for thr in (0.5, 0.8):
        def verdict(e, c):
            return "E" if e >= thr else ("C" if c >= 0.5 else "N")
        v = [(r, verdict(e, c)) for r, e, c in scored]
        f = [x for r, x in v if r["kind"] == "faithful"]
        d = [(r, x) for r, x in v if r["kind"] == "distorted"]
        by = {}
        for r, x in d:
            if r.get("type"):
                t = by.setdefault(r["type"], {"n": 0, "passed": 0}); t["n"] += 1; t["passed"] += x == "E"
        res[str(thr)] = {"faithful_verified": f.count("E"), "faithful_false_alarm": f.count("C"), "faithful_n": len(f),
                         "distorted_passed": sum(x == "E" for _, x in d), "distorted_contradiction": sum(x == "C" for _, x in d),
                         "distorted_n": len(d), "distorted_by_type": by}
    return res


def accuracy(tok, mdl, idx, data) -> float:
    P = probs(tok, mdl, idx, [(r["premise"], r["claim"]) for r in data])
    return round(float(np.mean([LABELS[i] == r["label"] for i, r in zip(P.argmax(1), data)])), 3)


def finetune(tok, mdl, idx, train, lr, epochs, seed, bs=16):
    random.seed(seed); torch.manual_seed(seed)
    opt = torch.optim.AdamW(mdl.parameters(), lr=lr, weight_decay=0.01)
    steps = epochs * ((len(train) + bs - 1) // bs)
    sch = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
    for _ in range(epochs):
        mdl.train(); random.shuffle(train)
        for i in range(0, len(train), bs):
            b = train[i:i + bs]
            y = torch.tensor([idx[r["label"]] for r in b]).cuda()
            loss = torch.nn.functional.cross_entropy(mdl(**encode(tok, mdl, [r["premise"] for r in b], [r["claim"] for r in b])).logits.float(), y)
            if not torch.isfinite(loss):
                raise RuntimeError("loss 가 nan/inf")
            loss.backward(); torch.nn.utils.clip_grad_norm_(mdl.parameters(), 1.0); opt.step(); sch.step(); opt.zero_grad()
    return float(loss)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True); ap.add_argument("--eval", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=int, default=3); ap.add_argument("--seeds", default="13,42,77")
    ap.add_argument("--save-dir", default="")
    a = ap.parse_args()
    data = [json.loads(l) for l in open(a.train, encoding="utf-8") if l.strip()]
    tr, dev = [r for r in data if r["split"] == "train"], [r for r in data if r["split"] == "dev"]
    ev = json.load(open(a.eval, encoding="utf-8"))
    out = {"gpu": torch.cuda.get_device_name(0), "train_pairs": len(tr), "dev_pairs": len(dev), "epochs": a.epochs, "models": {}}
    for label, (name, lr) in MODELS.items():
        t0 = time.time()
        tok, mdl, idx = load(name)
        res = {"hf_name": name, "params_m": round(sum(p.numel() for p in mdl.parameters()) / 1e6),
               "zero_shot": {"dev_acc": accuracy(tok, mdl, idx, dev), **{k: gate_eval(tok, mdl, idx, v) for k, v in ev.items()}},
               "finetuned": []}
        print(label, "zero-shot", json.dumps(res["zero_shot"], ensure_ascii=False)[:400], flush=True)
        del mdl; torch.cuda.empty_cache()
        for seed in [int(s) for s in a.seeds.split(",")]:
            tok, mdl, idx = load(name)
            loss = finetune(tok, mdl, idx, list(tr), lr, a.epochs, seed)
            r = {"seed": seed, "last_loss": round(loss, 4), "dev_acc": accuracy(tok, mdl, idx, dev),
                 **{k: gate_eval(tok, mdl, idx, v) for k, v in ev.items()}}
            res["finetuned"].append(r)
            print(label, "seed", seed, json.dumps(r, ensure_ascii=False)[:400], flush=True)
            if a.save_dir and seed == 42:
                d = f"{a.save_dir}/{name.split('/')[-1]}-legal"; mdl.save_pretrained(d); tok.save_pretrained(d)
            del mdl; torch.cuda.empty_cache()
        res["seconds"] = round(time.time() - t0)
        out["models"][label] = res
        json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("DONE", a.out, flush=True)


if __name__ == "__main__":
    main()
