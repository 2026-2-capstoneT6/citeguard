"""후속 질문: 예전 방식(항상 검색+판례로만 답) 대 도구 호출 하네스. 3개 상담 × 6종 질문."""
import json,sys,time,re,concurrent.futures as cf
sys.path.insert(0,'/workspace/citeguard'); sys.path.insert(0,'/workspace/citeguard/backend')
from dotenv import load_dotenv; load_dotenv('/workspace/citeguard/.env')
from ai.src.pipeline import run_followup, warmup
from ai.src.agent import run_followup_agent
from app.main import finalize
warmup()
reqs={x['id']:x['req'] for x in json.load(open('/workspace/req50.json'))}
first={x['id']:x['answer'] for x in json.load(open('/workspace/faith_in.json')) if 'answer' in x}
QS=[("legal","상대방이 과속했다면 제 책임이 줄어드나요?"),
    ("explain","방금 답변에서 말한 주의의무가 무슨 뜻인지 쉽게 설명해 주세요."),
    ("procedure","보험사에는 뭐부터 어떻게 말해야 하나요?"),
    ("worry","그럼 제가 많이 불리한 건가요?"),
    ("thanks","감사합니다, 이해됐어요."),
    ("statute","도로교통법 제25조가 정확히 뭐라고 되어 있나요?")]
jobs=[(i,k,q,m) for i in ("G01","G08","G25") for k,q in QS for m in ("agent",)]
def run(j):
    i,k,q,m=j; t=time.time()
    try:
        r=run_followup(reqs[i],first[i],[],q,_agent=False) if m=="old" else run_followup_agent(reqs[i],first[i],[],q)
        fin=finalize(r.raw_citations,r.answer); cs=fin["citations"]
        return dict(id=i,kind=k,q=q,mode=m,sec=round(time.time()-t,1),len=len(r.answer),answer=r.answer,
                    cites=[(c["ref_no"],c["verification"],c.get("consistency"),c.get("in_context")) for c in cs],
                    trust=fin["trust_band"],agent=getattr(r,"agent",None),han=len(re.findall(r"[一-鿿]",r.answer)))
    except Exception as e:
        return dict(id=i,kind=k,q=q,mode=m,err=repr(e)[:200])
with cf.ThreadPoolExecutor(6) as ex: out=list(ex.map(run,jobs))
json.dump(out,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
for k,_ in QS:
    for m in ("old","agent"):
        rows=[o for o in out if o["kind"]==k and o["mode"]==m]
        ok=[o for o in rows if "answer" in o]
        print(f"{k:9s} {m:5s} ok {len(ok)}/3 | len {[o['len'] for o in ok]} | sec {[o['sec'] for o in ok]} | cites {[len(o['cites']) for o in ok]} | notexist {sum(c[1]!='verified_exists' for o in ok for c in o['cites'])} | tools {[ [t['tool'] for t in (o['agent'] or {}).get('tools',[])] + (['FORCED'] if (o['agent'] or {}).get('forced_search') else []) for o in ok] if m=='agent' else ''} | err {[o['err'][:80] for o in rows if 'err' in o]}")
