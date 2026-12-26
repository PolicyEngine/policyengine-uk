"""engine.py YEARS : like chain.py, but the first version runs with its own locked packages, so an engine change is measured too."""
import collections,json,os,subprocess,sys,time
from pathlib import Path
import numpy as np
P=json.load(open('/tmp/fs/plan.json')); C=P['chain']; Y=[int(y) for y in sys.argv[1].split(',')]; O=Path('/tmp/fs/out'); O.mkdir(exist_ok=True); S=json.load(open(os.environ.get('FS_SET','/tmp/fs/set.json')))['homes']; REPO=os.getcwd()
H={h['id']:h for h in S}; ent={'person':np.array([h['id'] for h in S for u in h['units'] for _ in u['people']]),'benunit':np.array([h['id'] for h in S for u in h['units']]),'household':np.array([h['id'] for h in S])}
def sh(*a): r=subprocess.run(a,capture_output=True,text=True); assert not r.returncode,r.stderr[-400:]; return r.stdout
for i,(n,c,t) in enumerate(C): sh('git','worktree','add','--detach','-f',f'/tmp/w{i}',c); (Path('/tmp/v')/str(i)).mkdir(parents=True,exist_ok=True)
sh('uv','sync','--frozen','--extra','dev','--python','3.13','--quiet','--project','/tmp/w0'); print('old engine',sh('uv','run','--no-sync','--project','/tmp/w0','python','-c','import importlib.metadata as m; print(m.version("policyengine-core"))').strip(),'new engine',sh('uv','run','--no-sync','--project',REPO,'python','-c','import importlib.metadata as m; print(m.version("policyengine-core"))').strip(),flush=True)
J=[(i,y) for y in Y for i in range(len(C))]; live={}; bad=[]; t0=time.time()
if P.get('noise'): (Path('/tmp/v')/'n').mkdir(exist_ok=True); J.append(('n',Y[0]))
while J or live:
    while J and len(live)<4:
        i,y=J.pop(0); w=0 if i=='n' else i; d=f'/tmp/v/{i}'; f=open(f'{d}/{y}.log','w'); live[subprocess.Popen(['uv','run','--no-sync','--project','/tmp/w0' if i==0 else REPO,'python','/tmp/fs/one.py',d,str(y)],cwd=f'/tmp/w{w}',env={**os.environ,'PYTHONPATH':f'/tmp/w{w}'},stdout=f,stderr=subprocess.STDOUT)]=(i,y)
    for p in list(live):
        if p.poll() is not None:
            i,y=live.pop(p); L=open(f'/tmp/v/{i}/{y}.log').read(); print('ran',C[0 if i=='n' else i][0],i,y,f'{time.time()-t0:.0f}s',L.strip()[-160:].replace('\n',' ') if p.returncode==0 else 'FAILED '+L[-900:],flush=True)
    time.sleep(1)
def diff(a,b,n,title,years):
    M={}; new=set(); gone=set(); err={}; a,b=Path('/tmp/v')/str(a),Path('/tmp/v')/str(b)
    for y in years:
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
    vs=collections.Counter(v for d in M.values() for v in d); net=sorted((round(d['household_net_income'][0][1]-d['household_net_income'][0][0],2),h,y) for (h,y),d in M.items() if 'household_net_income' in d)
    R={'step':n,'title':title,'homes':len({h for h,_ in M}),'home_years':len(M),'new':sorted(new),'gone':sorted(gone),'errors':err,'variables':vs.most_common(),'years':collections.Counter(y for _,y in M),'regions':collections.Counter(H[h]['region'] for h,_ in M),'kinds':collections.Counter(H[h]['kind'] for h,_ in M),'net':net,'moves':[[h,y,d] for (h,y),d in sorted(M.items())]}
    (O/f"{n}-{'-'.join(map(str,years))}.json").write_text(json.dumps(R,default=str)); print(f"STEP {n} {years} | homes {R['homes']} home-years {R['home_years']} | net: {sum(x[0]>0 for x in net)} up {sum(x[0]<0 for x in net)} down, {net[0][0] if net else 0} to {net[-1][0] if net else 0} | errors changed {len(err)} | {title[:60]}",flush=True)
if P.get('noise'): diff(0,'n','noise','the same version twice',Y[:1])
for i in range(1,len(C)): diff(i-1,i,C[i][0],C[i][2],Y)
if len(C)>2: diff(0,len(C)-1,'whole','first against last',Y)
