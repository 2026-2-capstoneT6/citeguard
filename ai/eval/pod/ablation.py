"""같은 모델(Qwen2.5-32B AWQ)로 우리 기술 적용 전후 비교. 골든셋 50.
 A LLM 단독: 검색·근거 없이 사고 상황만 주고 판례를 들어 설명하게 함
 B 검색+LLM: 우리 검색으로 판례 5건을 넣어 답변 (Gate 표시 없음)
 C 검색+LLM+Gate: B 의 답변에 Citation Gate 결과를 붙임 (B 와 같은 답변)"""
import json,sys,re,concurrent.futures as cf
sys.path.insert(0,'/workspace/citeguard'); sys.path.insert(0,'/workspace/citeguard/backend')
from dotenv import load_dotenv; load_dotenv('/workspace/citeguard/.env')
from ai.src.llm import LLM
from ai.src.query import describe_request
from ai.src.citation import extract_citations
from ai.src.pipeline import warmup
from app.main import finalize
warmup()
items=json.load(open('/workspace/req50.json'))
SYS_A=("당신은 한국 교통사고 법률 정보를 안내하는 AI 입니다. 사용자의 사고 상황에 대해 관련 판례(사건번호)와 법령 조문을 근거로 들어 "
       "책임과 과실이 어떻게 판단되는 경향인지 한국어로 설명합니다. 900자 안팎.")
def a(x):
    try: return LLM().generate(SYS_A, "## 사고 상황\n"+describe_request(x['req'])+"\n\n이 사고에 대해 관련 판례와 법령을 근거로 설명해 주세요.").text.strip()
    except Exception as e: return "ERR "+repr(e)[:80]
with cf.ThreadPoolExecutor(10) as ex: A=list(ex.map(a,items))
faith={x['id']:x for x in json.load(open('/workspace/faith_in.json'))}
out=[]
for x,ans in zip(items,A):
    row={'id':x['id'],'gold':x['gold']}
    for name,text in (('A',ans),('B',faith[x['id']].get('answer',''))):
        raw=extract_citations(text) if text else []
        fin=finalize(raw,text) if text else {'citations':[],'trust_band':'unverified'}
        row[name]={'answer':text,'trust':fin['trust_band'],'cites':[{k:c.get(k) for k in ('ref_no','ref_type','verification','consistency','in_context','claim_text')} for c in fin['citations']]}
    out.append(row)
json.dump(out,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
for name in 'AB':
    cs=[c for r in out for c in r[name]['cites']]; case=[c for c in cs if c['ref_type']=='court_case']; st=[c for c in cs if c['ref_type']!='court_case']
    print(name,'답변',sum(bool(r[name]['answer']) and not r[name]['answer'].startswith('ERR') for r in out),'| 판례 인용',len(case),'DB 실존',sum(c['verification']=='verified_exists' for c in case),'| 조문 인용',len(st),'DB 실존',sum(c['verification']=='verified_exists' for c in st),'| 판례 인용 없는 답변',sum(not any(c['ref_type']=='court_case' for c in r[name]['cites']) for r in out),'| 정답 판례 인용',sum(any(c['ref_no']==r['gold'] for c in r[name]['cites']) for r in out),'| 한자 답변',sum(len(re.findall(r'[一-鿿]',r[name]['answer']))>5 for r in out))
