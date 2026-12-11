"""문장 전체 검사기 후보를 충실도 판정(474 주장)에 대어 본다.
  nli: 2단계 분류기로 (근거 조각, 주장) 쌍을 판정, 최대 entailment 가 기준 이상이면 '뒷받침'
  llm: 답변 모델에게 근거와 주장을 주고 뒷받침 여부를 묻는다
사용: python sent_check.py nli|llm 출력파일"""
import json,sys,re,os,concurrent.futures as cf
sys.path.insert(0,'/workspace/citeguard')
mode,outp=sys.argv[1],sys.argv[2]
judged={it['id']:it for it in json.load(open('/workspace/faith_judged.json'))['items']}
src={x['id']:x for x in json.load(open('/workspace/faith_in.json')) if 'answer' in x}
def blocks(ctx):
    parts=re.split(r'(?=\[근거 \d+\] 사건번호:)',ctx); out={}
    for p in parts:
        m=re.match(r'\[근거 \d+\] 사건번호:\s*(\S+)',p)
        if m: out[re.sub(r'[^0-9가-힣]','',m.group(1))]=p
    return out
rows=[]
for i,it in judged.items():
    b=blocks(src[i]['context'])
    for c in it['claims']:
        if c['verdict']=='na': continue
        key=re.sub(r'[^0-9가-힣]','',(c.get('cited_case') or '').split(',')[0])
        prem=[b[key]] if key in b else list(b.values())
        if c['type']=='situation': prem=[src[i]['situation']]+prem
        rows.append(dict(id=i,text=c['text'],type=c['type'],cited=bool(c.get('cited_case')),gold=c['verdict'],prem=prem))
print('claims',len(rows))
if mode=='nli':
    from ai.src.consistency import _probs,_pieces
    for r in rows:
        pieces=[x for p in r['prem'] for x in _pieces(p)]
        hyp=re.sub(r'[:：]?\s*\d{2,4}[가-힣]{1,3}\d+\s*$','',r['text'])
        P=[]
        for k in range(0,len(pieces),32): P.extend(_probs([(x,hyp) for x in pieces[k:k+32]]).tolist())
        r['ent']=max(p[0] for p in P); r['con']=max(p[2] for p in P)
else:
    from dotenv import load_dotenv; load_dotenv('/workspace/citeguard/.env')
    import httpx
    SYS=("너는 법률 답변 검사기다. [근거]만 보고 [주장]이 근거에 적힌 내용으로 뒷받침되는지 판정한다. 네 법률 지식은 쓰지 않는다. "
         "먼저 근거에서 주장과 가장 관련 있는 문장을 한 줄로 그대로 옮기고(없으면 '없음'), 그 문장이 주장의 조건·주체·결론을 모두 담고 있는지 따진다. "
         "일반적으로 맞는 말이라도 근거에 적혀 있지 않으면 뒷받침이 아니다. 주장에 붙은 판례가 다루지 않은 내용이면 뒷받침이 아니다. "
         "마지막 줄에 '판정: SUPPORTED' / '판정: UNSUPPORTED' / '판정: CONTRADICTED' 중 하나를 쓴다.")
    def ask(r):
        body={"model":"qwen","temperature":0,"max_tokens":220,"messages":[{"role":"system","content":SYS},{"role":"user","content":"[근거]\n"+"\n\n".join(r['prem'])[:9000]+"\n\n[주장]\n"+r['text']}]}
        try:
            o=httpx.post("http://127.0.0.1:18001/v1/chat/completions",json=body,timeout=120).json()["choices"][0]["message"]["content"].upper().split("판정")[-1]
        except Exception as e: o="ERR"
        r['llm']='contradicted' if 'CONTRA' in o else 'unsupported' if 'UNSUP' in o else 'supported' if 'SUPPORTED' in o else 'err'
    with cf.ThreadPoolExecutor(16) as ex: list(ex.map(ask,rows))
for r in rows: r.pop('prem')
json.dump(rows,open(outp,'w'),ensure_ascii=False)
def report(pred,name):
    good=[r for r in rows if r['gold']=='supported']; bad=[r for r in rows if r['gold']!='supported']
    caught=sum(not pred(r) for r in bad); fa=sum(not pred(r) for r in good); acc=(len(bad)-(len(bad)-caught)+len(good)-fa)/len(rows)
    print(f"{name:26s} 틀린 주장 잡음 {caught}/{len(bad)} ({100*caught/len(bad):.0f}%) | 맞는 주장 오경보 {fa}/{len(good)} ({100*fa/len(good):.0f}%) | 일치율 {100*acc:.1f}% | 표시된 것 중 실제 틀림 {100*caught/max(1,caught+fa):.0f}%")
if mode=='nli':
    for th in (0.5,0.8,0.9,0.95): report(lambda r,th=th: r['ent']>=th, f"nli ent>={th}")
    report(lambda r: r['ent']>=0.8 and r['con']<0.9, "nli ent>=0.8 & con<0.9")
else:
    print('err',sum(r['llm']=='err' for r in rows)); report(lambda r: r['llm']=='supported', "llm judge")
