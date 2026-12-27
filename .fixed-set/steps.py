"""steps.py PART : runs chain[PART] of plan.json, version by version, and writes for each step which households, years and results move"""
import collections,json,os,shutil,subprocess,sys,time
from pathlib import Path
import numpy as np
plan=json.load(open('/tmp/fs/plan.json')); C=plan['chains'][int(sys.argv[1])]; Y=plan['years']; O=Path('/tmp/fs/out'); O.mkdir(exist_ok=True); S=json.load(open('/tmp/fs/set.json'))['homes']
hp=np.array([h['id'] for h in S for u in h['units'] for _ in u['people']]); hb=np.array([h['id'] for h in S for u in h['units']]); hh=np.array([h['id'] for h in S]); ent={'person':hp,'benunit':hb,'household':hh}
def sh(*a,**k): return subprocess.run(a,capture_output=True,text=True,**k)
def run(c,tag):
    d=Path('/tmp/v')/tag; shutil.rmtree(d,ignore_errors=True); d.mkdir(parents=True); r=sh('git','checkout','-q','--force',c); assert not r.returncode,r.stderr[-300:]
    r=sh('uv','sync','--frozen','--extra','dev','--python','3.13','--quiet'); assert not r.returncode,r.stderr[-300:]
    t=time.time(); G=[Y[i::4] for i in range(4)]; ps=[subprocess.Popen(['uv','run','--no-sync','python','/tmp/fs/one.py',str(d),*map(str,g)],stdout=open(f'{d}/log{i}','w'),stderr=subprocess.STDOUT) for i,g in enumerate(G) if g]
    bad=[i for i,p in enumerate(ps) if p.wait()]
    for i in bad: print('RUN FAILED',tag,open(f'{d}/log{i}').read()[-900:],flush=True)
    if tag=='a' and not globals().get('told'):
        globals()['told']=1; print(''.join(open(f'{d}/log{i}').read() for i in range(4))[-6000:],flush=True)
    print('ran',tag,c[:10],f'{time.time()-t:.0f}s',open(f'{d}/log0').read().strip().split('\n')[-1][:120],flush=True); return d
def diff(a,b,n,title):
    M={}; new=set(); gone=set(); err={}
    for y in Y:
        if not (a/f'{y}.npz').exists() or not (b/f'{y}.npz').exists(): err[f'{y}']='no result'; continue
        A,B=np.load(a/f'{y}.npz'),np.load(b/f'{y}.npz'); ea,eb=(json.load(open(d/f'{y}.errors.json')) for d in(a,b))
        for v in sorted(set(ea)|set(eb)):
            if ea.get(v)!=eb.get(v): err[f'{y} {v}']=[ea.get(v),eb.get(v)]
        new|=set(B.files)-set(A.files); gone|=set(A.files)-set(B.files)
        for k in sorted(set(A.files)&set(B.files)):
            x,z=A[k],B[k]; e,v=k.split('|')
            if x.dtype.kind in 'fiub' and z.dtype.kind in 'fiub': x,z=x.astype(float),z.astype(float); m=~((np.abs(x-z)<=np.maximum(.005,1e-6*np.abs(x)))|(np.isnan(x)&np.isnan(z))|(x==z)); q=lambda i:[round(float(x[i]),2),round(float(z[i]),2)]
            else: m=x.astype(str)!=z.astype(str); q=lambda i:[str(x[i]),str(z[i])]
            for i in np.flatnonzero(m): M.setdefault((int(ent[e][i]),y),{}).setdefault(v,[]).append(q(i))
    H={h['id']:h for h in S}; vs=collections.Counter(v for d in M.values() for v in d); net=[]
    for (h,y),d in M.items():
        if 'household_net_income' in d: a0,b0=d['household_net_income'][0]; net.append((round(b0-a0,2),h,y))
    net.sort(); J={'step':n,'title':title,'homes':len({h for h,_ in M}),'home_years':len(M),'new':sorted(new),'gone':sorted(gone),'errors':err,'variables':vs.most_common(),'years':collections.Counter(y for _,y in M),'regions':collections.Counter(H[h]['region'] for h,_ in M),'kinds':collections.Counter(H[h]['kind'] for h,_ in M),'net':net,'moves':[[h,y,d] for (h,y),d in sorted(M.items())]}
    (O/f'{n}.json').write_text(json.dumps(J,default=str)); print(f"STEP {n} | homes {J['homes']} home-years {J['home_years']} | net income: {sum(x[0]>0 for x in net)} up, {sum(x[0]<0 for x in net)} down, from {net[0][0] if net else 0} to {net[-1][0] if net else 0} | errors changed {len(err)} | {title[:60]}",flush=True)
prev=run(C[0][1],'a')
if plan.get('noise'): diff(prev,run(C[0][1],'n'),f'noise-{sys.argv[1]}','the same version twice')
for i,(n,c,t) in enumerate(C[1:]):
    cur=run(c,'b' if i%2==0 else 'a'); diff(prev,cur,n,t); prev=cur
if plan.get('ends') and len(C)>2: pass
