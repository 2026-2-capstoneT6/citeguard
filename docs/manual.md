# CiteGuard 사용 설명서

교통사고 상황을 입력하면 관련 판례를 찾아 답하고, 답변에 인용된 판례가 실제로 있는지와 내용이 맞는지를 검사해 보여 주는 서비스입니다.
과실 비율을 판정하거나 법률 자문을 대신하지 않습니다.

- 1부는 서비스를 **쓰는 방법**입니다.
- 2부는 서비스를 **직접 실행하는 방법**입니다.
- 3부는 검증 기능을 **다른 프로그램에서 부르는 방법**입니다.

---

## 1부. 서비스 사용 방법

### 1. 접속

브라우저에서 서비스 주소로 들어갑니다. 첫 화면에서 **CiteGuard 사용해 보기**를 누릅니다.

![첫 화면](manual/img/00_landing.png)

### 2. 시작 전 안내 확인

처음 들어오면 안내 창이 뜹니다. 이 서비스는 참고용이며 변호사의 법률 자문을 대체하지 않는다는 내용입니다. **확인했습니다**를 누르면 닫힙니다.

![안내 창](manual/img/01_notice.png)

### 3. 사고 상황 입력

입력 방법은 두 가지입니다. 편한 쪽을 쓰면 됩니다.

**방법 A. 단계별 질문에 답하기**

신호 상태, 도로 형태, 내 차량의 움직임 등을 차례로 고릅니다. 앞의 답에 따라 다음 질문이 달라집니다.
해당하는 선택지가 없으면 아래 칸에 직접 적을 수 있습니다. 마지막 단계에서 사고 상황을 문장으로 적고 **판례 결과 보기**를 누릅니다.

![단계별 질문](manual/img/02_wizard.png)

**방법 B. 채팅으로 바로 시작**

화면 아래 입력칸에 사고 상황을 그대로 적고 보냅니다. 질문에 답하지 않아도 됩니다.
다만 단계별 질문에 답하면 사고 유형이 더 분명해져서 더 맞는 판례를 찾을 수 있습니다.

![채팅으로 바로 시작](manual/img/04_chat_start.png)

> 입력 예: 밤에 사거리에서 유턴 표시가 있는 곳에서 유턴을 했는데, 맞은편에서 직진해 오던 오토바이와 부딪혔어요. 신호는 빨간불이었어요.

### 4. 답변 읽기

약 10초 안에 답변이 나옵니다. 답변은 네 부분으로 되어 있습니다.

| 부분 | 내용 |
|---|---|
| 당신의 경우 | 입력한 상황이 판례에서 어떻게 다뤄지는 경향인지 |
| 판례와 법령을 종합하면 | 조건별로 정리한 경향 |
| 근거 판례와 법령 | 문장마다 근거가 된 판례 번호 |
| 확인해 볼 점 | 챙기면 좋은 사실관계와 증거 |

오른쪽에는 관련 판례 목록과 검증 등급이 나옵니다.

![답변](manual/img/05_answer.png)

### 5. 출처 확인

문장 끝의 **판례 번호**를 누르면 그 판례가 오른쪽에 열립니다.

| 표시 | 뜻 |
|---|---|
| 검증 완료 (초록) | 판례가 실제로 있고, 답변 내용이 판결 내용과 일치함 |
| 부분 검증 (회색) | 판례는 실제로 있으나, 답변 내용이 판결에서 직접 뒷받침되는지는 확인되지 않음. 원문을 직접 확인해야 함 |

검증 결과 아래에는 판시사항과 판결요지 원문이 그대로 나옵니다. 답변과 직접 대조할 수 있습니다.

![출처와 판결 원문](manual/img/06_case_open.png)

데이터베이스에 없는 판례 번호는 답변에 나오더라도 화면에 근거로 표시하지 않습니다.

### 6. 이어서 묻기

아래 입력칸에 궁금한 점을 이어서 물을 수 있습니다. 질문의 종류에 따라 다르게 답합니다.

| 질문 예 | 동작 |
|---|---|
| 처벌은 얼마나 받게 되나요? | 판례를 다시 검색해 근거를 붙여 답합니다 |
| 도로교통법 제25조가 뭐라고 되어 있나요? | 조문 원문을 조회해 답합니다 |
| 주의의무가 무슨 뜻인가요? | 판례 없이 쉬운 말로 풀어 줍니다 |
| 보험사에는 뭐부터 말해야 하나요? | 절차를 순서대로 안내합니다 |

법적 판단이 담긴 문장에 근거가 될 판례를 찾지 못하면 "확인된 판례만으로는 단정하기 어렵습니다"라고 답합니다.

![이어 묻기](manual/img/07_followup.png)

### 7. 그 밖의 기능

- **새 상담**: 왼쪽 메뉴에서 새 상담을 시작합니다.
- **상담 내역**: 지난 상담이 브라우저에 저장되어 다시 열 수 있습니다. 다른 기기나 브라우저에서는 보이지 않습니다.
- **입력 정보**: 내가 고른 항목과 적은 내용을 다시 볼 수 있습니다.
- **도움말**: 화면 각 부분의 설명을 순서대로 보여 줍니다.
- **답변 별점**: 답변이 도움이 되었는지 1~5점으로 남길 수 있습니다.
- **모바일**: 휴대폰 브라우저에서도 같은 순서로 쓸 수 있습니다.

### 8. 알아 둘 점

- 다루는 범위는 **교차로 교통사고** 판례(민사·형사) 1,783건과 관련 법령 조문입니다. 범위 밖의 상황은 "유사한 판례를 찾지 못했습니다"라고 나올 수 있습니다.
- 과실 비율을 숫자로 알려 주지 않습니다. 판례에 같은 상황의 비율이 명시된 경우에만 그 판례의 판단을 소개합니다.
- AI가 작성한 답변이라 틀릴 수 있습니다. 소송·합의·보험 처리처럼 중요한 결정 전에는 변호사 등 전문가와 상담해야 합니다.

---

## 2부. 직접 실행하는 방법

저장소에는 코드만 들어 있습니다. 판례 데이터와 모델은 아래 순서로 준비합니다.

### 필요한 것

| 항목 | 내용 |
|---|---|
| Python 3.11 이상, Node 20 이상 | 백엔드·AI, 프론트엔드 |
| PostgreSQL 16 + pgvector | 판례와 embedding 저장 |
| GPU | 검색 모델(BGE-M3, bge-reranker)과 NLI 분류기는 6GB급에서 동작. 답변 모델을 직접 올리려면 Qwen2.5-32B AWQ 기준 24GB 이상 권장 (시연은 96GB GPU 한 대에서 실행) |
| 법제처 Open API 인증값 | 판례·법령 수집에 필요 (`LAW_OC`) |

### 순서

```bash
# 1) 코드와 환경
git clone https://github.com/2026-2-capstoneT6/citeguard.git && cd citeguard
cp .env.example .env                      # 값 채우기
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt -r ai/requirements.txt

# 2) DB
docker run -d --name citeguard-db -e POSTGRES_USER=citeguard -e POSTGRES_PASSWORD=devpassword \
  -e POSTGRES_DB=citeguard -p 5432:5432 \
  -v "$(pwd)/backend/db/init:/docker-entrypoint-initdb.d:ro" pgvector/pgvector:pg16   # 처음 뜰 때 schema 를 만든다

# 3) 판례·법령 수집과 적재 (법제처 API)
python ai/scripts/collect_cases.py --fulltext --type 민사 --type 형사
python ai/scripts/load_cases.py
python ai/scripts/load_statutes.py
python ai/scripts/embed_chunks.py         # BGE-M3 embedding

# 4) 프론트엔드 빌드
cd frontend && npm install && npm run build && cd ..

# 5) 서버 실행 (빌드한 화면도 함께 제공)
uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
```

브라우저에서 `http://localhost:8000` 으로 들어갑니다.

### 답변 모델 고르기

| 방식 | 설정 | 비고 |
|---|---|---|
| 공개 모델을 직접 실행 | `LLM_PROVIDER=openai`, `LLM_BASE_URL=http://127.0.0.1:18001/v1`, `LLM_MODEL=qwen` | `deploy/pod/vllm_up.sh` 로 vLLM 서버를 띄움. 발표 시연에 쓴 구성 |
| 외부 API | `LLM_PROVIDER=gemini` 와 API 키 | GPU 없이 실행할 때 |

### 모델 파일

모델 가중치는 크기 때문에 저장소에 넣지 않았습니다.

- **공개 모델** (BGE-M3, bge-reranker-v2-m3, mDeBERTa-v3, Qwen2.5-32B-Instruct-AWQ): 처음 실행할 때 자동으로 내려받습니다.
- **직접 fine-tuning한 NLI 분류기** (`ai/models/mdeberta-base-legal-v1`): 아래 명령으로 다시 만들 수 있습니다. RTX 4090 기준 약 3분입니다.

```bash
python ai/scripts/make_nli_data.py                       # 판결요지에서 학습 쌍 생성
python ai/scripts/exp_nli_legal.py --train train.jsonl --eval eval.json --out results.json --save-dir ai/models
mv ai/models/*-legal ai/models/mdeberta-base-legal-v1     # 저장 폴더 이름은 "<모델 이름>-legal" 이다
```

  입력 파일을 만드는 방법은 두 스크립트의 머리말에 있습니다. 만든 뒤 `.env` 에 `CONSISTENCY_MODEL=ai/models/mdeberta-base-legal-v1` 을 적습니다. 지정하지 않으면 공개 모델을 그대로 씁니다.

### 발표 시연과 같은 구성으로 실행하기

`.env` 에 아래 값을 더합니다. 각 값의 뜻은 `ai/README.md` 의 환경 변수 표에 있습니다.

```
RETRIEVE_QUERY=text
RETRIEVE_MODE=vector
RETRIEVE_TAG_BOOST=1
RERANK_ENABLED=1
CONSISTENCY_ENABLED=1
FOLLOWUP_MODE=agent
CITEGUARD_MCP=1
```

GPU 서버에 올리는 스크립트는 `deploy/pod/` 에, 측정에 쓴 스크립트는 `ai/eval/` 과 `ai/eval/pod/` 에 있습니다.

---

## 3부. 검증 기능을 다른 프로그램에서 쓰기

### REST

글 속의 판례·조문 인용을 검사합니다.

```bash
curl -X POST http://localhost:8000/api/verify -H 'content-type: application/json' \
  -d '{"text":"유턴 차량의 책임이 크다고 판단하였습니다: 2015도9746\n… 주의의무는 없다: 99다30428"}'
```

```json
{ "인용_수": 2, "실존_확인": 1, "찾지_못함": 1,
  "인용": [
    { "인용": "2015도9746", "종류": "판례", "실존": "확인 불가 (DB에 없는 번호)" },
    { "인용": "99다30428",  "종류": "판례", "실존": "실존 확인", "내용_일치": "일치" } ] }
```

### MCP

`CITEGUARD_MCP=1` 로 실행하면 `/mcp` 주소에서 MCP 서버가 열립니다(Streamable HTTP). MCP를 지원하는 AI 앱에 이 주소를 등록하면 아래 도구를 쓸 수 있습니다.

| 도구 | 하는 일 |
|---|---|
| `verify_citations(text)` | 글 속 판례·조문의 실존과 내용 일치 검사 |
| `search_cases(query)` | 상황 문장으로 판례 검색 |
| `get_case(case_no)` | 판시사항·판결요지 원문 |
| `get_statute(law_name, article)` | 법령 조문 원문 |

API 전체 명세는 `docs/api.md` 에 있습니다.
