import json,time,re,urllib.request,sys
items=json.load(open('/workspace/req20all.json')); res=[]
for x in items:
    t=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/api/consultations',data=json.dumps(x['req']).encode(),headers={'content-type':'application/json'}),timeout=120)
        d=json.loads(r.read())
    except Exception as e:
        res.append({'id':x['id'],'err':str(e)[:100]}); print(x['id'],'ERR',e); continue
    a=d['answer']; han=len(re.findall(r'[一-鿿]',a)); hangul=len(re.findall(r'[가-힣]',a))
    cs=d['citations']
    row={'id':x['id'],'sec':round(time.time()-t,1),'len':len(a),'han':han,'hangul':hangul,'cases':sum(c['ref_type']=='court_case' for c in cs),
         'exists':sum(c['verification']=='verified_exists' for c in cs),'n':len(cs),'cons':[c['consistency'] for c in cs if c['ref_type']=='court_case'],
         'gold_cited':any(c['ref_no']==x['gold'] for c in cs),'trust':d['trust_band'],'answer':a}
    res.append(row); print({k:v for k,v in row.items() if k!='answer'},flush=True)
json.dump(res,open(sys.argv[1],'w'),ensure_ascii=False,indent=1)
