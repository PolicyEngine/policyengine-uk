"""make_cases.py OUT : the second fixed set, written ONCE. Part A: every existing test case, with the changes that variants() makes. Part B: homes at, a pound below and a pound above every money limit in the parameters, 2015 to 2031."""
import collections,glob,hashlib,json,re,sys
import yaml
from policyengine_uk import CountryTaxBenefitSystem
from policyengine_core.parameters import Parameter,ParameterScale
O=sys.argv[1]; T=CountryTaxBenefitSystem(); V=T.variables; ENT={'people':'person','persons':'person','person':'person','benunits':'benunit','benunit':'benunit','households':'household','household':'household'}
plain=lambda x: x if isinstance(x,(int,float,str,bool,type(None))) else {str(k):plain(v) for k,v in x.items()} if isinstance(x,dict) else [plain(v) for v in x] if isinstance(x,(list,tuple)) else str(x)
KIND={}
def kind(n):
    if n not in KIND:
        v=V.get(n); KIND[n]=None if v is None else [v.entity.key,'money' if getattr(v,'unit',None)=='currency-GBP' and v.value_type in(int,float) else 'enum' if getattr(v,'possible_values',None) is not None else 'bool' if v.value_type is bool else 'other',[e.name for e in v.possible_values] if getattr(v,'possible_values',None) is not None else None]
    return KIND[n]
A=[]; skip=collections.Counter()
for f in sorted(glob.glob('policyengine_uk/tests/policy/**/*.yaml',recursive=True)):
    d=yaml.load(open(f),Loader=yaml.CSafeLoader); d=d if isinstance(d,list) else [d]
    for j,t in enumerate(d):
        i=plain(t.get('input') or {}); R={k:v for k,v in i.items() if '.' in k}; I={k:v for k,v in i.items() if '.' not in k}
        if t.get('reforms') : skip['code reform']+=1; continue
        if 'axes' in I: skip['axes']+=1; continue
        ents=[k for k in I if k in ENT and isinstance(I[k],dict)]
        if ents:
            S={}; 
            for k in ents:
                e=ENT[k]; S[e]=I[k] if k in('people','persons','benunits','households') else {k:I[k]}
            if set(I)-set(ents): skip['mixed']+=1; continue
        else:
            if any(isinstance(v,list) for v in I.values()): skip['lists']+=1; continue
            S={'person':{'person':{}},'benunit':{'benunit':{'members':['person']}},'household':{'household':{'members':['person']}}}; bad=False
            for k,v in I.items():
                e=kind(k)
                if e is None: bad=True; break
                S[e[0]][e[0]][k]=v
            if bad: skip['unknown variable']+=1; continue
        out=[]
        def names(o):
            for k,v in o.items():
                if k in V: out.append(k)
                elif isinstance(v,dict): names(v)
        names(t.get('output') or {}); st=[]
        for e,m in S.items():
            for a,b in m.items():
                for n,v in (b or {}).items():
                    x=kind(n) if n in V else None
                    if x and x[1] in('bool','enum') and n not in('region','country','local_authority') and not isinstance(v,(dict,list)): st.append([e,a,n,v,x])
        s=None
        if st:
            h=int(hashlib.sha256(f'{f}|{j}'.encode()).hexdigest(),16); e,a,n,v,x=st[h%len(st)]; s=[e,a,n,(not v) if x[1]=='bool' else [z for z in x[2] if z!=v][h//7%max(1,len(x[2])-1)]]
        A.append({'file':f[len('policyengine_uk/tests/policy/'):],'n':j,'name':str(t.get('name'))[:120],'period':str(t.get('period')),'reform':R,'input':S,'outputs':sorted(set(out)),'status':s})
G=collections.Counter((a['period'],json.dumps(a['reform'],sort_keys=True),tuple(sorted((e,n,tuple(sorted(v)) if isinstance(v,dict) else '') for e,m in a['input'].items() for b in m.values() for n,v in (b or {}).items()))) for a in A)
print('cases',len(A),'left out',dict(skip),'groups',len(G),'reform texts',len({json.dumps(a['reform'],sort_keys=True) for a in A}),flush=True)
# part B
RX=re.compile(r'thresh|limit|max|min|cap|disregard|allowance|band|upper|lower|floor|ceiling|exempt|trigger|start|bracket|rates?$|scale|taper'); PER={'year':1,'month':12,'week':52,'day':365}
B=[]; seen=collections.defaultdict(dict)
def per(m): return PER.get(str(m.get('period') or m.get('threshold_period') or 'year'),1)
for p in T.parameters.get_descendants():
    n=p.name
    if not n.startswith('gov.') or n.startswith(('gov.economic','gov.obr','gov.ons','gov.contrib','gov.simulation','gov.policyengine')): continue
    if not isinstance(p,Parameter): continue
    m=p.metadata or {}; q=getattr(p,'parent',None); pm=(getattr(q,'metadata',None) or {}); pq=(getattr(getattr(q,'parent',None),'metadata',None) or {})
    th=n.endswith('.threshold'); unit=str(m.get('unit') or (pm.get('threshold_unit') or pq.get('threshold_unit') if th else None))
    if not (th and unit in('currency-GBP','None') or unit=='currency-GBP' and RX.search(n.lower())): continue
    src=p; m={**pq,**pm,**m} if th else m
    for y in range(2015,2032):
        try: v=float(src(f'{y}-04-30'))
        except Exception: continue
        if not (v==v and 1<=abs(v)<5e6): continue
        L=round(v*per(m),2)
        if 50<=L<=5e6: seen[y].setdefault(L,n)
MONEY={'hmrc.income_tax':('employment_income','self_employment_income','private_pension_income','dividend_income','savings_interest_income','property_income'),'cgt':('capital_gains_before_response',),'stamp|lbtt|ltt|land_trans|land_and':('main_residential_property_purchased','additional_residential_property_purchased','non_residential_property_purchased')}
def incomes(n):
    if re.search('stamp|lbtt|ltt|land_trans',n): return 'price',MONEY['stamp|lbtt|ltt|land_trans|land_and']
    if 'cgt' in n or 'capital_gains' in n: return 'tax',MONEY['cgt']
    if re.search('income_tax|national_insurance|student_loan|pension',n) and '.dwp.' not in n: return 'tax',MONEY['hmrc.income_tax']
    if re.search('dwp|council_tax|dfc|social_security|local_auth|revenue_scotland|wales|scotland',n): return 'benefit',('employment_income','self_employment_income','private_pension_income','savings')
    return 'other',('employment_income','self_employment_income')
K={'tax':('single','pensioner','family'),'price':('single',),'benefit':('single','lone parent','disabled','carer','pensioner','pensioner couple','family'),'other':('single','lone parent','family')}
for y in sorted(seen):
    for L,n in sorted(seen[y].items()):
        k,inc=incomes(n)
        for i in inc:
            if i not in V: continue
            if L>5e5 and k!='price': continue
            for kd in K[k]: B.append([y,L,n,i,kd])
print('limits a year',{y:len(v) for y,v in seen.items()},'homes a year',dict(collections.Counter(b[0] for b in B)),'x3',flush=True); print('income names missing',[i for t in list(MONEY.values())+[('savings',)] for i in t if i not in V])
json.dump({'made':'2026-12-25','cases':A,'kinds':{k:v[1] for k,v in KIND.items() if v and v[1]!='other'},'limits':B},open(f'{O}/cases.json','w'),separators=(',',':'),sort_keys=True); print('bytes',len(open(f'{O}/cases.json').read()),'sha256',hashlib.sha256(open(f'{O}/cases.json','rb').read()).hexdigest())
