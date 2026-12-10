import json,time,urllib.request,statistics as st
items=json.load(open('/workspace/req50.json'))[20:30]; U='http://127.0.0.1:8000'
F=[];A=[]
for x in items:
    r=dict(x['req']); r['stream']=True; t0=time.time()
    cid=json.loads(urllib.request.urlopen(urllib.request.Request(U+'/api/consultations',data=json.dumps(r).encode(),headers={'content-type':'application/json'}),timeout=60).read())['consultation_id']
    s=urllib.request.urlopen(U+'/api/consultations/%s/stream'%cid,timeout=120); first=None;cur=None
    for line in s:
        line=line.decode()
        if line.startswith('event:'): cur=line[6:].strip()
        if cur=='token' and first is None and line.startswith('data:'): first=time.time()-t0
    if first: F.append(first)
    A.append(time.time()-t0)
print('n',len(A),'첫 글자 중앙값 %.1f 최대 %.1f | 전체 중앙값 %.1f 최대 %.1f'%(st.median(F),max(F),st.median(A),max(A)),'| 첫 글자 3초 이내',sum(f<=3 for f in F),'전체 10초 이내',sum(a<=10 for a in A))
