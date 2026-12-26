"""one.py OUTDIR YEAR... : every variable of the checked-out model for the fixed households, one file per year"""
import json,os,sys,time,warnings
import numpy as np
warnings.filterwarnings('ignore')
import policyengine_uk; from policyengine_uk import Simulation
print('model',policyengine_uk.__file__,flush=True)
S=json.load(open(os.environ.get('FS_SET','/tmp/fs/set.json')))['homes']; out=sys.argv[1]
ONLY={'state_pension_use_assessed_category_d':2026}   # the model refuses this mode in earlier years, for everybody in the simulation
keep=lambda d,y: {k:v for k,v in d.items() if y>=ONLY.get(k,0)}
def situation(y):
    P,B,H={},{},{}
    for h in S:
        allp=[]
        for j,u in enumerate(h['units']):
            m=[]
            for i,p in enumerate(u['people']): n=f"p{h['id']}_{j}_{i}"; P[n]={k:{str(y):v} for k,v in keep(p,y).items()}; m.append(n)
            B[f"b{h['id']}_{j}"]={'members':m,**{k:{str(y):v} for k,v in u['inputs'].items()}}; allp+=m
        H[f"h{h['id']}"]={'members':allp,**{k:{str(y):v} for k,v in h['inputs'].items()}}
    return {'people':P,'benunits':B,'households':H}
for y in map(int,sys.argv[2:]):
    t=time.time(); sim=Simulation(situation=situation(y)); V=sim.tax_benefit_system.variables; r={}; e={}
    for n in sorted(V):
        v=V[n]
        try:
            a=sim.calculate(n,y); a=np.asarray(a.decode_to_str() if hasattr(a,'decode_to_str') else a)
            if a.dtype==object: a=a.astype(str)
            r[v.entity.key+'|'+n]=a
        except Exception as x: e[n]=(type(x).__name__+': '+str(x))[:160]
    np.savez(f'{out}/{y}.npz',**r); json.dump(e,open(f'{out}/{y}.errors.json','w')); print(y,len(r),'variables',len(e),'errors',f'{time.time()-t:.0f}s',flush=True); w={}
    for n,x in e.items(): w.setdefault(x,[]).append(n)
    for x,n in sorted(w.items(),key=lambda a:-len(a[1]))[:6]: print('  ERR',y,len(n),n[:3],x,flush=True)
