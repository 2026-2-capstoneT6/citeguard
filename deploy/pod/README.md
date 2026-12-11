# GPU 서버(RunPod Pod) 실행 스크립트

발표 시연에 쓴 구성입니다. GPU 한 대에 PostgreSQL, 백엔드, 답변 모델(vLLM)을 함께 올립니다.

| 스크립트 | 하는 일 |
|---|---|
| `vllm_up.sh` | vLLM 설치 후 `Qwen/Qwen2.5-32B-Instruct-AWQ` 를 `127.0.0.1:18001` 에 띄움 (tool call 사용) |
| `vllm_up_bf16.sh` | 양자화하지 않은 원본 모델로 띄움 (속도 비교용. 22 tokens/s, AWQ 는 66 tokens/s) |
| `backend_up.sh` | 백엔드를 `0.0.0.0:8000` 에 띄움 (빌드한 프론트도 함께 제공) |
| `swap.sh` | 모델 서버를 바꾼 뒤 뜰 때까지 기다리고 한 번 호출해 확인 |
| `tool_on.sh` | vLLM 에 tool call 옵션을 켜고 다시 띄운 뒤 도구 호출이 되는지 확인 |

경로는 `/workspace/...` 기준입니다. 포트 8001 은 Pod 템플릿의 nginx 가 쓰고 있어 18001 을 썼습니다.

## 시연 구성의 환경 변수

`.env` 에 넣은 값 중 비밀이 아닌 것입니다. DB 접속 정보와 API 키는 환경에 맞게 따로 넣습니다.

```
MCP_ALLOWED_HOSTS=<pod-id>-8000.proxy.runpod.net   # /mcp 를 공개 주소로 받을 때. 없으면 이 컴퓨터에서 온 요청만 받는다
LLM_PROVIDER=openai
LLM_MODEL=qwen
LLM_BASE_URL=http://127.0.0.1:18001/v1
LLM_TIMEOUT=120
RETRIEVE_QUERY=text
RETRIEVE_MODE=vector
RETRIEVE_TAG_BOOST=1
RERANK_ENABLED=1
CONSISTENCY_ENABLED=1
CONSISTENCY_MODEL=ai/models/mdeberta-base-legal-v1
CONSISTENCY_SHOW_CONTRADICTION=0
FOLLOWUP_MODE=agent
CITEGUARD_MCP=1
CITEGUARD_PUBLIC=1
RATE_LIMIT_PER_10MIN=300
```

## 순서

1. PostgreSQL 16 + pgvector 설치, 판례·조각·법령 테이블 복원 (또는 `ai/scripts/` 로 다시 수집·적재)
2. `vllm_up.sh` 실행, `curl 127.0.0.1:18001/v1/models` 로 확인
3. 프론트 빌드(`frontend/dist`)를 올린 뒤 `backend_up.sh` 실행
4. Pod 의 8000 포트를 HTTP 로 열면 `https://<pod-id>-8000.proxy.runpod.net` 으로 접속
