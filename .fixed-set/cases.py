"""cases.py PART OF : the second fixed set, part A: this machine's share of the groups of existing cases with their variants, on every version of plan.json. Child mode: cases.py run OUT PART OF. Cases with the same period, reform and entered inputs share one simulation, so nobody gets another home's defaults."""
import collections,hashlib,json,os,subprocess,sys,time,warnings
from pathlib import Path
F=os.environ.get('FS_CASES','/tmp/fs/cases.json')
MAIN='household_net_income household_tax household_benefits hbai_household_net_income income_tax national_insurance universal_credit housing_benefit council_tax_benefit pension_credit child_benefit child_benefit_less_tax_charge tax_credits working_tax_credit child_tax_credit income_support jsa_income esa_income carers_allowance carer_support_payment attendance_allowance pip dla state_pension extended_childcare_entitlement tax_free_childcare targeted_childcare_entitlement universal_childcare_entitlement winter_fuel_allowance student_loan_repayment maintenance_loan capital_gains_tax stamp_duty_land_tax lbtt land_transaction_tax gov_tax gov_spending'.split()
def key(a): return (a['period'],json.dumps(a['reform'],sort_keys=True),json.dumps(sorted({json.dumps([e,n,sorted(v) if isinstance(v,dict) else '']) for e,m in a['input'].items() for b in m.values() for n,v in (b or {}).items()})))
def variants(a,kinds):
    """the case itself, a pound more and a pound less in every money input that isn't nil, a year older, a year younger, one other status"""
    def change(f): return {e:{i:{n:({p:f(e,i,n,x) for p,x in v.items()} if isinstance(v,dict) else v if isinstance(v,list) else f(e,i,n,v)) for n,v in (b or {}).items()} for i,b in m.items()} for e,m in a['input'].items()}
    num=lambda x: isinstance(x,(int,float)) and not isinstance(x,bool)
    yield 'as is',a['input']
    for nm,d in(('+1',1),('-1',-1)):
        c=change(lambda e,i,n,x: x+d if num(x) and x!=0 and kinds.get(n)=='money' and not (d<0 and 0<x<1) else x)
        if c!=a['input']: yield nm,c
    born=any('date_of_birth' in (b or {}) for b in a['input'].get('person',{}).values())  # an entered birthday fixes the age: another age stops the whole simulation
    for nm,d in(() if born else (('older',1),('younger',-1))):
        c=change(lambda e,i,n,x: x+d if num(x) and n=='age' and x+d>=0 else x)
        if c!=a['input']: yield nm,c
    if a['status']: E,I,N,X=a['status']; yield 'status',change(lambda e,i,n,x: X if (e,i,n)==(E,I,N) else x)
if sys.argv[1]!='run':
    P=json.load(open('/tmp/fs/plan.json')); C=P['chain']; part,of=int(sys.argv[1]),int(sys.argv[2]); REPO=os.getcwd(); Path('/tmp/fs/out').mkdir(exist_ok=True); J=[]
    for i,(n,c,t) in enumerate(C):
        r=subprocess.run(['git','worktree','add','--detach','-f',f'/tmp/w{i}',c],capture_output=True,text=True); assert not r.returncode,r.stderr[-300:]; Path(f'/tmp/c{i}').mkdir(exist_ok=True); J+=[(i,k) for k in range(2)]
    live={}
    while J or live:
        while J and len(live)<4: i,k=J.pop(0); f=open(f'/tmp/c{i}/{k}.log','w'); live[subprocess.Popen(['uv','run','--no-sync','--project',REPO,'python','/tmp/fs/cases.py','run',f'/tmp/c{i}/{k}.json',str(part*2+k),str(of*2)],cwd=f'/tmp/w{i}',env={**os.environ,'PYTHONPATH':f'/tmp/w{i}','OMP_NUM_THREADS':'1'},stdout=f,stderr=subprocess.STDOUT)]=(i,k)
        for p in list(live):
            if p.poll() is not None: i,k=live.pop(p); L=open(f'/tmp/c{i}/{k}.log').read().strip(); print('ran',C[i][0],k,L[-300:].replace('\n',' ') if not p.returncode else 'FAILED '+L[-1500:],flush=True)
        time.sleep(1)
    R=[{**json.load(open(f'/tmp/c{i}/0.json')),**json.load(open(f'/tmp/c{i}/1.json'))} for i in range(len(C))]
    def far(x,y):
        if isinstance(x,(int,float)) and isinstance(y,(int,float)): return not (x==y or abs(x-y)<=max(.005,1e-6*abs(x)) or (x!=x and y!=y))
        return x!=y
    for i in range(1,len(C)):
        a,b=R[i-1],R[i]; M={}
        for k in sorted(set(a)|set(b)):
            x,y=a.get(k),b.get(k); d={v:[x.get(v),y.get(v)] for v in set(x or {})|set(y or {}) if x is not None and y is not None and any(far(p,q) for p,q in zip(x.get(v) or ['none'],y.get(v) or ['none']))} if x!=y else {}
            if d: M[k]=d
        json.dump({'step':C[i][0],'title':C[i][2],'part':part,'moves':M,'cases':len(b)},open(f'/tmp/fs/out/cases-{C[i][0]}-{part}.json','w')); print(f"STEP {C[i][0]} part {part} | cases with variants {len(b)} | moved {len(M)} | {C[i][2][:60]}",flush=True)
    sys.exit()
warnings.filterwarnings('ignore'); import numpy as np
from policyengine_uk import CountryTaxBenefitSystem
from policyengine_core.simulations import SimulationBuilder
from policyengine_core.reforms import Reform,set_parameter
out,part,of=sys.argv[2],int(sys.argv[3]),int(sys.argv[4]); D=json.load(open(F)); KD=D['kinds']; G=collections.defaultdict(list)
for k,a in enumerate(D['cases']): G[key(a)].append((k,a))
mine=[g for g in sorted(G) if int(hashlib.sha256('|'.join(g).encode()).hexdigest(),16)%of==part]; mine.sort(key=lambda g:g[1]); BASE=CountryTaxBenefitSystem(); cur=(None,None); R={}; t0=time.time(); PL={'person':'people','benunit':'benunits','household':'households'}; bad=collections.Counter()
def system(rf):
    global cur
    if rf=='{}': return BASE
    if cur[0]!=rf:
        mods=[set_parameter(k,v,return_modifier=True,period='year:2000:40') for k,v in json.loads(rf).items()]
        class r(Reform):
            def apply(self):
                for m in mods: self.parameters=m(self.parameters)
        cur=(rf,r(BASE))
    return cur[1]
for z,g in enumerate(mine):
    S={'people':{}}; own=[]
    for k,a in G[g]:
        for nm,x in variants(a,KD):
            q=f'{k}_{nm}'; ids={}
            for e,m in x.items():
                S.setdefault(PL[e],{})
                for i,b in m.items():
                    b=dict(b or {})
                    if e!='person':
                        for r in ('members','adults','children','parents'):
                            if r in b: b[r]=[f'{q}|{p}' for p in ([b[r]] if isinstance(b[r],str) else b[r])]
                    S[PL[e]][f'{q}|{i}']=b; ids.setdefault(e,[]).append(f'{q}|{i}')
            own.append((q,a,ids))
    names=sorted({v for _,a,_ in own for v in a['outputs']})
    try:
        T=system(g[1]); B=SimulationBuilder(); B.set_default_period(g[0]); s=B.build_from_dict(T,S); s.default_calculation_period=B.default_period
    except Exception as e:
        m=type(e).__name__+': '+str(e)[:120]; bad[m[:70]]+=1
        for q,_,_ in own: R[q]={'build':[m]}
        continue
    pop={e:list(B.get_ids(PL[e])) for e in PL}; at={e:collections.defaultdict(list) for e in PL}
    for e in PL:
        for j,i in enumerate(pop[e]): at[e][str(i).split('|')[0]].append(j)
    for q,_,_ in own: R[q]={}
    for v in dict.fromkeys(names+MAIN):
        w=T.variables.get(v)
        if w is None: continue
        try:
            x=s.calculate(v,B.default_period if w.definition_period!='year' or v in names else str(B.default_period)[:4] if str(B.default_period)[:4].isdigit() else B.default_period); x=x.decode_to_str() if hasattr(x,'decode_to_str') else np.asarray(x); x=[float(f'{float(k):.7g}') if x.dtype.kind in 'fiub' else str(k) for k in x]
        except Exception as e: x=None; m=type(e).__name__+': '+str(e)[:100]
        for q,_,_ in own: R[q][v]=[x[j] for j in at[w.entity.key][q]] if x is not None else [m]
    if z%100==0: print(z,'of',len(mine),f'{time.time()-t0:.0f}s',flush=True)
json.dump(R,open(out,'w')); print('groups',len(mine),'cases with variants',len(R),f'{time.time()-t0:.0f}s','not built',dict(bad.most_common(5)))
