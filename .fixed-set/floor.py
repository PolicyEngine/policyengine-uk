"""floor.py LABEL OUT : Universal Credit in 2020-21 for every home of the saved sets and for 600 drawn trading couples (each in both orders), as the checked-out model gives it and with the minimum income floor suspended, as it was all that year (SI 2020/371 reg 2). One json file."""
import glob,json,os,random,sys
import numpy as np
from policyengine_uk import Simulation
Y=2020; label,out=sys.argv[1:3]; os.makedirs(os.path.dirname(out),exist_ok=True)
def couples():
    r=random.Random(3381); H=[]
    for i in range(600):
        def ad():
            t=r.random()<.65; return {'age':r.choice([22,28,33,35,35,41,41,50,58]),'weekly_hours':r.choice([0,0,10,16,20,30,30,37.5]),**({'self_employment_income':r.choice([500,2000,4000,6000,6000,9000,14000,20000])} if t else {}),**({'employment_income':r.choice([3000,8000,8000,12000,18000])} if not t or r.random()<.15 else {})}
        a,b=ad(),ad()
        if 'self_employment_income' not in a and 'self_employment_income' not in b: a['self_employment_income']=6000
        if r.random()<.3: b=dict(a)
        kids=[{'age':r.choice([0,1,1,2,3,4,6,9,12,14])} for _ in range(r.choice([0,1,1,1,2,3]))]; reg=r.choice(['LONDON','NORTH_WEST','SCOTLAND','WALES','NORTHERN_IRELAND','SOUTH_WEST']); ho={'region':reg,'tenure_type':'RENT_PRIVATELY','rent':r.choice([0,5200,7800,10400])}
        for o in ((a,b),(b,a)): H.append({'id':len(H),'units':[{'people':[dict(o[0]),dict(o[1]),*map(dict,kids)],'inputs':{'would_claim_uc':True}}],'inputs':dict(ho)})
    return H
def sit(S,law):
    P,B,K={},{},{}
    for h in S:
        al=[]
        for j,u in enumerate(h['units']):
            m=[]
            for i,p in enumerate(u['people']): n=f"p{h['id']}_{j}_{i}"; P[n]={k:{str(Y):v} for k,v in p.items() if k!='state_pension_use_assessed_category_d'}; m.append(n); P[n].update({'uc_mif_applies':{str(Y):False}} if law else {})
            B[f"b{h['id']}_{j}"]={'members':m,**{k:{str(Y):v} for k,v in u['inputs'].items()}}; al+=m
        K[f"h{h['id']}"]={'members':al,**{k:{str(Y):v} for k,v in h['inputs'].items()}}
    return {'people':P,'benunits':B,'households':K}
R={}
sets=[(os.path.basename(f)[:-5],json.load(open(f))['homes']) for f in sorted(glob.glob('/tmp/fs/income-*.json'))+['/tmp/fs/set.json']]+[('drawn-trading-couples',couples())]
for n,S in sets:
    R[n]={}
    for law in (0,1):
        s=Simulation(situation=sit(S,law))
        R[n]['law' if law else 'model']={v:[round(float(x),2) for x in s.calculate(v,Y,map_to='household').values] if hasattr(s.calculate(v,Y,map_to='household'),'values') else [round(float(x),2) for x in np.asarray(s.calculate(v,Y,map_to='household'))] for v in ('universal_credit','household_net_income')}
    print(label,n,len(S),flush=True)
json.dump(R,open(out,'w'))
