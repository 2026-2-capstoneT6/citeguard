# 시연 질문 문구별로 전부 "검증 완료"가 나오는 비율, 그리고 이어지는 질문의 결과.
import json,time,urllib.request,concurrent.futures as cf,sys
B='http://127.0.0.1:8000'
def post(p,body): return json.loads(urllib.request.urlopen(urllib.request.Request(B+p,data=json.dumps(body).encode(),headers={'content-type':'application/json'}),timeout=110).read())
E=dict(signal="",road_type="",accident_type="",weather="",is_night=False,my_vehicle="",my_movement="",other_vehicle="",other_movement="",road_width=None,first_entry=None,centerline=None,injury_party="",has_injury=False,my_violations=[],other_violations=[])
WB=dict(E,signal="green_arrow",road_type="intersection_signal",accident_type="side_impact",weather="clear",my_vehicle="car",my_movement="left_turn",other_vehicle="car",other_movement="straight",injury_party="none",my_violations=["none"],other_violations=["signal_violation"])
WC=dict(E,signal="green",road_type="intersection_signal",accident_type="side_impact",weather="clear",my_vehicle="car",my_movement="straight",other_vehicle="car",other_movement="left_turn",injury_party="none",my_violations=["none"],other_violations=["signal_violation"])
P={"B1":(E,"신호등 있는 사거리에서 좌회전 신호를 받고 좌회전하다가, 맞은편에서 신호를 위반하고 직진하던 승용차와 부딪혔어요. 제 과실도 있나요?"),
   "B2":(E,"좌회전 신호에 맞춰 좌회전하는데, 맞은편 차가 빨간불을 무시하고 직진해 와서 부딪혔어요. 신호를 지킨 저도 상대가 신호를 어길 것까지 예상하고 조심했어야 하나요?"),
   "C1":(E,"파란불에 교차로를 거의 다 지나갔는데, 뒤늦게 신호를 무시하고 왼쪽에서 들어와 좌회전하던 차와 부딪혔어요. 제가 그 차까지 예상하고 조심했어야 하나요?"),
   "C1w":(WC,"파란불에 교차로를 거의 다 지나갔는데, 뒤늦게 신호를 무시하고 왼쪽에서 들어와 좌회전하던 차와 부딪혔어요. 제가 그 차까지 예상하고 조심했어야 하나요?"),
   "B2w":(WB,"좌회전 신호에 맞춰 좌회전하는데, 맞은편 차가 빨간불을 무시하고 직진해 와서 부딪혔어요. 신호를 지킨 저도 상대가 신호를 어길 것까지 예상하고 조심했어야 하나요?")}
def one(k):
    w,d=P[k]
    try: r=post('/api/consultations',dict(w,description=d))
    except Exception as e: return k,None,'ERR'
    return k,r,[(c['ref_no'],c['ref_type'][:5],c['consistency'][:5]) for c in r['citations']]
N=int(sys.argv[1]); jobs=[k for k in P for _ in range(N)]
with cf.ThreadPoolExecutor(6) as ex: res=list(ex.map(one,jobs))
good={}
for k in P:
    r=[x for x in res if x[0]==k]; g=0
    for _,d,cs in r:
        cases=[c for c in cs if c[1]=='court'] if isinstance(cs,list) else []
        ok=bool(cases) and all(c[2]=='entai' for c in cases)
        g+=ok
        if ok and k not in good: good[k]=d
    print(k,'판례 전부 초록',g,'/',len(r),'|',[ [c[0]+':'+c[2] for c in cs] if isinstance(cs,list) else cs for _,d,cs in r],flush=True)
k=sys.argv[2] if len(sys.argv)>2 else 'B2'
keep=good.get(k)
if keep:
    print('FIRST',k,keep['answer'][:500].replace('\n',' / '))
    cid=keep['consultation_id']; hist=[]
    for q in ["상대방이 신호를 위반했다는 건 어떻게 입증하나요?","상대 차가 과속까지 했다면 제 책임은 어떻게 되나요?","도로교통법 제5조가 뭐라고 되어 있나요?","감사합니다, 이해됐어요."]:
        t=time.time()
        try:
            r=post(f'/api/consultations/{cid}/messages',{"message":q,"history":hist})
            print('FU',q,'|',round(time.time()-t,1),'s |',r.get('trust_band'),[(c['ref_no'],c['verification'][:8],c['consistency'][:5]) for c in r.get('citations',[])],'|',r['answer'][:260].replace('\n',' '),flush=True)
            hist+=[{"role":"user","text":q},{"role":"ai","text":r['answer']}]
        except Exception as e: print('FU',q,'ERR',str(e)[:200])
