#!/bin/bash
pgrep -f "vllm-env/bin/vllm" >/dev/null || { nohup /workspace/vllm_up.sh > /workspace/vllm.log 2>&1 & }
for i in $(seq 1 60); do curl -s -m 3 http://127.0.0.1:18001/v1/models | grep -q qwen && { echo READY $((i*10))s; break; }; sleep 10; done
tr "\r" "\n" < /workspace/vllm.log | grep -i "error\|KV cache size\|Traceback" | cut -c1-200 | tail -5
curl -s http://127.0.0.1:18001/v1/chat/completions -H "content-type: application/json" -d '{"model":"qwen","max_tokens":300,"temperature":0,"messages":[{"role":"user","content":"교차로 사고에서 과실을 따질 때 살펴보는 요소를 길게 설명해 줘."}]}' -o /tmp/o.json -w "%{time_total}s\n"
python3 -c 'import json;d=json.load(open("/tmp/o.json"));print(d["usage"]["completion_tokens"]);print(d["choices"][0]["message"]["content"][:300])'
nvidia-smi --query-gpu=memory.used --format=csv,noheader
