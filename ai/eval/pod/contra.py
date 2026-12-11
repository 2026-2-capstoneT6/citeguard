import json,urllib.request,psycopg
items={x['id']:x for x in json.load(open('/workspace/req50.json'))}
prev=json.load(open('/workspace/run50_legal2.json'))
ids=[r['id'] for r in prev if 'contradiction' in r.get('cons',[])][:7]
conn=psycopg.connect('postgresql://cg:cg@127.0.0.1:5432/cg'); n=0
for i in ids:
    d=json.loads(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8000/api/consultations',data=json.dumps(items[i]['req']).encode(),headers={'content-type':'application/json'}),timeout=120).read())
    for c in d['citations']:
        if c.get('consistency')=='contradiction':
            n+=1
            row=conn.execute("select coalesce(holding,''), coalesce(summary,'') from cases where case_no=%s",(c['ref_no'],)).fetchone() or ('','')
            print(f"[{i}] {c['ref_no']} score={c.get('consistency_score')}\n 주장: {c.get('claim_text')}\n 판시: {(row[0] or row[1])[:420]}\n")
print('contradictions shown',n,'from',len(ids),'questions')
