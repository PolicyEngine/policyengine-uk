"""Throwaway: drawn made-up homes, the change against main's rule and the law. Not for merging."""
import contextlib, random, collections, time, hashlib
T0=time.time()
import pytest
from policyengine_uk import Simulation
ADD="additional_residential_property_purchased"; NON="non_residential_property_purchased"; MAIN="property_purchased"
GROSS="lifetime_isa_withdrawals"; ALLOC="lifetime_isa_withdrawals_towards_first_home"
OUT=["stamp_duty_land_tax","land_and_buildings_transaction_tax","land_transaction_tax","lifetime_isa_withdrawal_charge","household_net_income","universal_credit"]
NEW=hasattr(Simulation,"_entered_for_its_year")
@contextlib.contextmanager
def as_main(on):
    if not (on and NEW): yield; return
    old=Simulation._entered_for_its_year
    Simulation._entered_for_its_year=lambda self,v: False
    try: yield
    finally: Simulation._entered_for_its_year=old
def draw(r):
    y=r.randint(2015,2027); two=r.random()<.3; couple=r.random()<.5
    region=r.choice(["LONDON","NORTH_WEST","SCOTLAND","WALES","NORTHERN_IRELAND"])
    people={}; bus={}
    for b in range(2 if two else 1):
        m=[]
        for k in range(2 if couple else 1):
            n=f"p{b}{k}"; m.append(n)
            people[n]={"age":{y:r.choice([25,39,45,59,60,70])},"employment_income":{y:r.choice([0,12_570,30_000,120_000])},"self_employment_income":{y:r.choice([0,0,-5_000,9_000])}}
        bus[f"b{b}"]={"members":m}
    h={"members":list(people),"region":{y:region},"rent":{y:0},"main_residence_value":{y:r.choice([0,125_000,250_000,300_000,425_001,925_000])}}
    ev=[]  # variable, holder, year, date text or None, amount
    for v in (MAIN,ADD,NON):
        for yy in range(y,y+3):
            if r.random()<.3:
                a=True if v==MAIN else r.choice([-1000,0,39_999,40_000,125_000,250_000,300_000,1_500_001])
                ev.append((v,None,yy,None if r.random()<.5 else r.choice([f"{yy}-06",f"{yy}-11",f"{yy+1}-02",f"month:{yy}-04:12",f"year:{yy}-04"]),a))
    for n in people:
        for yy in range(y,y+3):
            if r.random()<.25:
                ev.append((GROSS,n,yy,None if r.random()<.5 else r.choice([f"{yy}-06",f"{yy}-11",f"{yy+1}-02"]),r.choice([-100,0,1,4_000,10_000])))
    r.shuffle(ev)
    return y,people,bus,h,ev,region
def build(d,law):
    y,people,bus,h,ev,_=d
    p={k:{a:dict(b) for a,b in v.items()} for k,v in people.items()}; hh={k:(dict(v) if isinstance(v,dict) else v) for k,v in h.items()}
    for v,n,yy,dt,a in ev:
        (p[n] if n else hh).setdefault(v,{})[str(yy) if law or not dt else dt]=a
    if law:  # every other year is nil by hand
        for v in {e[0] for e in ev}:
            for holder in ([hh] if v in (MAIN,ADD,NON) else list(p.values())):
                for yy in range(y,y+4): holder.setdefault(v,{}).setdefault(str(yy),False if v==MAIN else 0)
    return {"people":p,"benunits":bus,"households":{"h":hh}}
def go(s,ys,reform):
    try:
        sim=Simulation(situation=s,**({"reform":{"gov.hmrc.income_tax.allowances.personal_allowance.amount":13_000}} if reform else {}))
        return {(o,yy):[round(float(x),2) for x in sim.calculate(o,yy)] for o in OUT for yy in ys}
    except Exception as e: return "ERR "+type(e).__name__+" "+str(e)[:80]
@pytest.mark.parametrize("shard",range(8))
def test_drawn(shard):
    r=random.Random(77_000+shard); tab=collections.Counter(); big={}; errs=collections.Counter(); n=0; dig=''
    for i in range(45):
        if time.time()-T0>840: break
        n+=1; d=draw(r); y,ev=d[0],d[4]; ys=range(y,y+4); rf=i%15==0
        with as_main(True): m=go(build(d,False),ys,rf); law=go(build(d,True),ys,rf)
        c=go(build(d,False),ys,rf)
        if n<=6: dig=hashlib.sha256((dig+repr(m)).encode()).hexdigest()[:12]
        if any(isinstance(x,str) for x in (m,c,law)): errs[str([x[:90] if isinstance(x,str) else "ok" for x in (m,c,law)])]+=1; continue
        for (o,yy),mv in m.items():
            for j,(a,b,l) in enumerate(zip(mv,c[o,yy],law[o,yy])):
                if o=="lifetime_isa_withdrawal_charge": E=[e for e in ev if e[0]==GROSS and e[1]==list(d[1])[j]]
                else: E=[e for e in ev if e[0]!=GROSS]
                now=[e for e in E if e[2]==yy]; kind=("dated" if any(e[3] for e in now) else "")+("+annual" if any(not e[3] for e in now) else "") or "nothing"
                before="after annual" if any(e[2]<yy and not e[3] for e in E) else "after dated" if any(e[2]<yy for e in E) else "first"
                dm,dc=abs(a-l),abs(b-l)
                res="same" if abs(a-b)<.011 else "NEARER" if dc<dm-.011 else "FURTHER" if dc>dm+.011 else "other"
                grp="ISA" if o.startswith("life") else "tax" if o in OUT[:3] else o
                k=(grp,"entry this year: "+kind,before,res); tab[k]+=1
                if res in("FURTHER","other") and dc-dm>big.get(k,(0,))[0]: big[k]=(dc-dm,d[5],yy,a,b,l,[e[:1]+e[2:] for e in E])
    rows=[f"ZZ shard {shard} new={NEW} homes {n} main digest of 6 {dig} errs {dict(errs)}"]
    rows+=[f"ZZ {k} n={v}" for k,v in sorted(tab.items()) if k[-1]!="same" and k[0] in("ISA","tax")]
    rows+=[f"ZZ {g} "+str({x:sum(v for k,v in tab.items() if k[0]==g and k[-1]==x) for x in("same","NEARER","FURTHER","other")}) for g in("ISA","tax","household_net_income","universal_credit")]
    top=sorted(((v,k) for k,v in big.items() if k[0]in("tax","ISA")),key=lambda t:-t[0][0])[:1]
    rows+=[f"ZZ big {k[0]} {k[1]} {v[1:]}"[:390] for v,k in top]
    (pytest.fail)("\n".join(rows),pytrace=False)
