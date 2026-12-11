#!/bin/bash
grep -q "enable-auto-tool-choice" /workspace/vllm_up.sh || sed -i 's|--gpu-memory-utilization 0.60|--gpu-memory-utilization 0.60 --enable-auto-tool-choice --tool-call-parser hermes|' /workspace/vllm_up.sh
tail -2 /workspace/vllm_up.sh
kill $(pgrep -f "bin/vllm serve") 2>/dev/null; sleep 10
nohup /workspace/vllm_up.sh > /workspace/vllm.log 2>&1 &
for i in $(seq 1 60); do curl -s -m 3 http://127.0.0.1:18001/v1/models | grep -q qwen && { echo READY $((i*10))s; break; }; sleep 10; done
tr "\r" "\n" < /workspace/vllm.log | grep -i "tool\|error" | cut -c1-200 | tail -4
python3 - <<'PY'
import json,urllib.request
tools=[{"type":"function","function":{"name":"search_cases","description":"교통사고 판례를 검색한다. 법적 판단(과실, 책임, 처벌 등)에 근거가 필요할 때 부른다.","parameters":{"type":"object","properties":{"query":{"type":"string","description":"사고 상황과 쟁점을 담은 한국어 검색 문장"}},"required":["query"]}}}]
def ask(q):
    body={"model":"qwen","temperature":0.2,"max_tokens":400,"tools":tools,"tool_choice":"auto","messages":[{"role":"system","content":"너는 교통사고 판례 안내 도우미다. 법적 판단이 필요한 질문이면 search_cases 도구로 판례를 찾은 뒤 답하고, 인사나 절차 안내처럼 판례가 필요 없는 질문은 바로 한국어로 답한다."},{"role":"user","content":q}]}
    r=json.loads(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:18001/v1/chat/completions",data=json.dumps(body).encode(),headers={"content-type":"application/json"}),timeout=60).read())
    m=r["choices"][0]["message"]; print(q,"->",[ (t["function"]["name"],t["function"]["arguments"]) for t in (m.get("tool_calls") or [])] or (m.get("content") or "")[:120])
for q in ["신호 없는 교차로에서 좌회전하다 직진 오토바이랑 부딪히면 누구 과실이 더 커요?","고마워요, 이해했어요","보험사에는 뭐부터 말해야 해요?","상대가 과속했으면 제 책임이 줄어드나요?","방금 말한 주의의무가 무슨 뜻이에요?"]: ask(q)
PY
