import json,time,urllib.request,sys,concurrent.futures as cf,statistics as st
items=json.load(open('/workspace/req50.json'))
def one(x):
    t=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/api/consultations',data=json.dumps(x['req']).encode(),headers={'content-type':'application/json'}),timeout=180)
        json.loads(r.read()); return time.time()-t
    except Exception as e: return None
for n in (5,10,20):
    t0=time.time()
    with cf.ThreadPoolExecutor(n) as ex: res=list(ex.map(one, items[:n]))
    ok=[r for r in res if r]
    print(f"동시 {n}명: 성공 {len(ok)}/{n}, 중앙값 {st.median(ok):.1f}초, 최대 {max(ok):.1f}초, 전체 {time.time()-t0:.1f}초",flush=True)
