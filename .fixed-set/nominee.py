"""nominee.py SIDE YEAR : Universal Credit of drawn couples (each in both orders) for one year, as the checked-out model gives it (SIDE), or `law`: with the floor suspended, the first member nominated, the second nominated. `count YEAR` compares."""
import json,os,random,sys
import numpy as np
side,Y=sys.argv[1],int(sys.argv[2]); O='/tmp/fs/out'; os.makedirs(O,exist_ok=True)
FLAGS=['uc_is_adopter_in_first_year','uc_is_responsible_foster_parent_of_child_under_one','uc_is_foster_parent_or_new_friend_or_family_carer']
def homes():
    r=random.Random(3381*100+Y); H=[]
    for i in range(480):
        def ad():
            t=r.random()<.65; return {'age':r.choice([22,28,33,35,35,41,41,50,58]),'hours_worked':52*r.choice([0,0,10,16,20,30,30,37.5]),**({'self_employment_income':r.choice([500,2000,4000,6000,6000,9000,14000,20000])} if t else {}),**({'employment_income':r.choice([3000,8000,8000,12000,18000])} if not t or r.random()<.15 else {})}
        a,b=ad(),ad()
        if 'self_employment_income' not in a and 'self_employment_income' not in b: a['self_employment_income']=6000
        if r.random()<.3: b=dict(a)
        flag=None
        if r.random()<.1: flag=r.choice(FLAGS); a[flag]=True
        kids=[{'age':r.choice([0,1,1,2,3,4,6,9,12,14])} for _ in range(r.choice([1,1,1,2,3]) if flag else r.choice([0,1,1,1,2,3]))]
        ho={'region':r.choice(['LONDON','NORTH_WEST','SCOTLAND','WALES','NORTHERN_IRELAND','SOUTH_WEST']),'tenure_type':'RENT_PRIVATELY','rent':r.choice([0,5200,7800,10400])}
        for f,o in ((0,(a,b)),(1,(b,a))): H.append({'flag':flag,'at':f,'people':[dict(o[0]),dict(o[1]),*map(dict,kids)],'kids':len(kids),'in':dict(ho)})
    return H
H=homes()
def award(mode):
    from policyengine_uk import Simulation
    P,B,K={},{},{}
    for n,h in enumerate(H):
        m=[]
        for i,p in enumerate(h['people']):
            q={**p}
            if mode=='nofloor' and i<2: q['uc_mif_applies']=False
            if mode in ('first','second') and h['kids']: q['uc_is_responsible_carer']=i==(mode=='second')
            P[f'p{n}_{i}']={k:{str(Y):v} for k,v in q.items()}; m.append(f'p{n}_{i}')
        B[f'b{n}']={'members':m,'would_claim_uc':{str(Y):True}}; K[f'h{n}']={'members':m,**{k:{str(Y):v} for k,v in h['in'].items()}}
    s=Simulation(situation={'people':P,'benunits':B,'households':K}); return [round(float(x),2) for x in np.asarray(s.calculate('universal_credit',Y))]
if side=='count':
    L=json.load(open(f'{O}/law-{Y}.json')); S={k:json.load(open(f'{O}/{k}-{Y}.json')) for k in('main','without','fix')}; S['later']=S['fix'] if Y>=2021 else S['main']; R={}
    for k,a in S.items():
        w=[0,0]; gap=0
        for n,h in enumerate(H):
            opts=[L['first'][n],L['second'][n]]
            if h['flag']: opts=[opts[h['at']]]
            z=L['nofloor'][n]
            if Y==2020: opts=[z]
            if Y==2021: opts=[4/12*z+8/12*x for x in opts]
            d=min(abs(a[n]-x) for x in opts); w[bool(h['flag'])]+=d>1; gap+=d
        R[k]=[*w,round(gap/len(H),1)]
    R['homes']=[sum(not h['flag'] for h in H),sum(bool(h['flag']) for h in H)]; json.dump(R,open(f'{O}/count-{Y}.json','w')); print('COUNT',Y,R)
else:
    out={m:award(m) for m in('nofloor','first','second')} if side=='law' else award(side); json.dump(out,open(f'{O}/{side}-{Y}.json','w')); print(side,Y,len(H))
