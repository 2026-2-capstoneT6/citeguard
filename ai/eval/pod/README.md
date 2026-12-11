# GPU 서버에서 돌린 측정 스크립트

2026-12-10 ~ 12-11 에 시연 서버(RunPod, RTX PRO 6000 96GB)에서 실제로 돌린 스크립트입니다. 경로가 `/workspace/...` 로 적혀 있으니
다른 환경에서 쓰려면 경로를 바꿔야 합니다. 모두 우리 서버의 백엔드(`127.0.0.1:8000`)와 vLLM(`127.0.0.1:18001`)만 부르고 외부 API 는 쓰지 않습니다.

| 스크립트 | 재는 것 | 결과 파일 (`ai/eval/results/`) |
|---|---|---|
| `run20.py`, `run50.py` | 서비스 경로로 질문 20·50개의 답변 생성, 인용 실존, 답변 시간 | `pod_qwen32b_awq_golden50_answers*.json` |
| `run_han.py` | 답변에 한자가 섞이는지 (중국어 답변 문제) | 위와 같음 (`han` 항목) |
| `ablation.py` | 같은 모델로 모델 단독 / 검색+LLM / +Citation Gate 비교 | `ablation_qwen_v2.json` |
| `faith_gen.py` | 충실도 판정용 답변과 근거 묶음 생성 | `faithfulness_pod_qwen_v1.json` |
| `fu_test.py` | 이어지는 질문 18건 (질문 6종 × 상담 3건) | `followup_agent_v4_linefix.json` |
| `sent_check.py`, `sent_check2.py` | 문장 단위 검사기 후보 비교 (LLM 한 단어 판정) | `sentence_check_llm_v1.json`, `_v2.json` |
| `contra.py` | NLI 분류기가 모순으로 본 인용 점검 | (화면 출력) |
| `conc.py` | 동시 5·10·20명 요청 | (화면 출력) |
| `ttft.py` | 첫 token 까지의 시간 | (화면 출력) |

입력으로 쓰는 `/workspace/req50.json` 은 `ai/eval/data/golden_set_v1.jsonl` 의 50문항을 요청 형식으로 바꾼 것이고,
`/workspace/faith_in.json` 은 `faith_gen.py` 가 만든 파일입니다.

홈서버에서 돌리는 평가 스크립트(`eval_fixtures.py`, `eval_golden.py`, `exp_search_text.py` 등)는 한 단계 위 `ai/eval/` 에 있습니다.
