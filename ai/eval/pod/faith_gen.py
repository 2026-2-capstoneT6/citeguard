"""충실도 판정용: 골든셋 50문항의 답변과, 그 답변에 실제로 넣어 준 근거 문서를 같이 저장한다."""
import json,sys,time,concurrent.futures as cf
sys.path.insert(0,'/workspace/citeguard')
from dotenv import load_dotenv; load_dotenv('/workspace/citeguard/.env')
from ai.src.pipeline import _retrieve, _load_docs, warmup
from ai.src.prompt import SYSTEM, build_user_prompt, render_docs
from ai.src.query import describe_request
from ai.src.llm import LLM
items=json.load(open('/workspace/req50.json')); warmup()
pre=[]
for x in items:                       # 검색은 순서대로(모델 잠금), 생성만 동시에
    q,hits,n,t=_retrieve(x['req']); docs=_load_docs(hits) if hits else []
    pre.append((x,hits,docs))
def gen(p):
    x,hits,docs=p
    if not hits: return {'id':x['id'],'insufficient':True}
    t=time.time(); a=LLM().generate(SYSTEM, build_user_prompt(x['req'],docs)).text.strip()
    return {'id':x['id'],'situation':describe_request(x['req']),'context':render_docs(docs),'answer':a,'sec':round(time.time()-t,1)}
with cf.ThreadPoolExecutor(10) as ex: out=list(ex.map(gen,pre))
json.dump(out,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
ok=[o for o in out if 'answer' in o]; print('ok',len(ok),'insufficient',len(out)-len(ok),'ctx chars median',sorted(len(o['context']) for o in ok)[len(ok)//2])
