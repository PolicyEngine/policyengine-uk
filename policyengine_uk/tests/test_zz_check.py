"""Checker's own price of one taxpayer, in whole hundredths of a penny; no model code."""
import random
from fractions import Fraction as F
PAR = {  # allowance, basic limit, dividend allowance, dividend rates, transfer
 2016:(11000,32000,5000,"0.075","0.325",1100), 2017:(11500,33500,5000,"0.075","0.325",1150),
 2018:(11850,34500,2000,"0.075","0.325",1190), 2020:(12500,37500,2000,"0.075","0.325",1250),
 2021:(12570,37700,2000,"0.075","0.325",1260), 2022:(12570,37700,2000,"0.0875","0.3375",1260),
 2023:(12570,37700,1000,"0.0875","0.3375",1260), 2024:(12570,37700,500,"0.0875","0.3375",1260),
 2025:(12570,37700,500,"0.0875","0.3375",1260), 2026:(12570,37700,500,"0.1075","0.3575",1260)}
# Scottish bands on non-savings income: (upper end of band, rate); last limit of a rate the test allows
SCOT = {2016:([(32000,20),(150000,40),(None,45)],32000),
 2024:([(2306,19),(13991,20),(31092,21),(62430,42),(125140,45),(None,48)],31092),
 2025:([(2827,19),(14921,20),(31092,21),(62430,42),(125140,45),(None,48)],31092)}
def price(x,s,d,B,DA,r,h,psa,bands):
    lo=F(0); t=F(0)
    for top,rate in bands:
        top = x if top is None else min(x,top)
        if top>lo: t+=(top-lo)*F(rate,100); lo=top
    # savings: nil inside the starting band above x, then the allowance, then by the UK limits
    start=max(F(0),min(s,5000-x)); nil=min(s-start,psa); a=x+start+nil; b=x+s
    t+=F(1,5)*max(0,min(b,B)-a)+F(2,5)*max(0,b-max(a,B))
    a=b+min(d,DA); b=b+d
    return t+r*max(0,min(b,B)-a)+h*max(0,b-max(a,B))
def solve(year,pay,sav,div,recipient=True,cut=0,scot=False,gift=0,pension=0,DA=None):
    PA,B0,da,r,h,tr=PAR[year]; DA=da if DA is None else DA; r=F(r);h=F(h)
    pay,sav,div,gift,pension=(F(str(v)) for v in (pay,sav,div,gift,pension))
    G=gift*F(5,4); B=B0+G; PA=F(PA)-(tr if cut else 0)+pension
    bands,lim=(SCOT[year] if scot else ([(37700,20),(150000,40),(None,45)],None))
    if not scot: bands=[(B,20),(None,40)]; lim=B
    else: bands=[((t+G if t>=lim else t) if t else None,q) for t,q in bands]; lim=lim+G
    if scot and year==2016: pass
    T=max(F(0),pay+sav+div-PA); M=0 if (cut or not recipient) else F(tr,5)
    higher=T>B or (scot and False)
    psa=F(500 if higher else 1000)
    e=[F(0),F(5000),psa,DA*F(1),B,lim]+([bands[i][0] for i in range(len(bands)-1)])
    pts=sorted({F(0),pay,sav,div,T,*e,*(p+q for p in e for q in e),*(p-q for p in e for q in e),*(T-p for p in e),*(T-p-q for p in e for q in e),T-sav,T-div,T-sav-div,*(B-p-q for p in e for q in (sav,div,psa,DA)),*(lim-p for p in(sav,div)),*(5000+psa-p for p in (sav,))})
    X=[p for p in pts if 0<=p<=pay]; S=[p for p in pts if 0<=p<=sav]; D=[p for p in pts if 0<=p<=div]
    sh=set()
    for x in X:
        for s in S:
            if 0<=T-x-s<=div: sh.add((x,s,T-x-s))
        for d in D:
            if 0<=T-x-d<=sav: sh.add((x,T-x-d,d))
    for s in S:
        for d in D:
            if 0<=T-s-d<=pay: sh.add((T-s-d,s,d))
    def rate_ok(x,s,d,most):
        if x>lim: return False
        # savings at the higher rate?
        if x+s>B and x+s>max(x,F(5000))+psa: return False
        return x+s+d<=B or d<=most
    def bill(DAx,most):
        return [(price(x,s,d,B,DAx,r,h,psa,bands)-(M if rate_ok(x,s,d,most) else 0),d,rate_ok(x,s,d,most)) for x,s,d in sh]
    hyp=bill(F(0),F(0))
    if T<=B: ba=True
    else:
        a=[t for t,d,_ in hyp if d==0]; o=[t for t,d,_ in hyp if d>0]
        ba=bool(a) and (not o or min(a)<min(o))
    real=bill(F(DA),F(DA) if ba else F(0)); old=bill(F(DA),F(0))
    best=min(t for t,_,_ in real)
    return max(F(0),best), any(ok for t,_,ok in real if t==best), T==B, max(F(0),min(t for t,_,_ in old))
def rows(year,n,seed,scot=False,cut=False):
    q=random.Random(seed); PA,B,DA,_,_,tr=PAR[year]; out=[]
    lim=SCOT[year][1] if scot else B
    while len(out)<n:
        s=q.choice([q.randrange(1,60000),q.randrange(1,1200000),1,50000,50001,100000]); d=q.choice([q.randrange(1,60000),q.randrange(1,500000),1,DA*100,DA*100+1])
        g=q.choice([0,0,0,8000,q.randrange(1,99999)]); p=q.choice([0,0,0,q.randrange(1,300000)])
        base=q.choice([B,B,B,lim])*100
        off=q.choice([0,min(s,50000),50000,DA*100,50000+DA*100,q.randrange(0,60000+DA*100)])+q.choice([-100,-2,-1,0,1,2,100])
        pay=base+off+(PA-(tr if cut else 0))*100-s-d+p
        if pay>0: out.append((pay/100,s/100,d/100,g/100,p/100))
    return out
import numpy as np
import pytest
from policyengine_uk import Simulation


def build(year, R, cut, region, reform=None):
    P, B, H = {}, {}, {}
    for i, (a, b, c, g, p) in enumerate(R):
        P[f"r{i}"] = {"age": {year: 40}, "employment_income": {year: a}, "savings_interest_income": {year: b},
                      "dividend_income": {year: c}, "gift_aid": {year: g}, "personal_pension_contributions": {year: p}}
        if cut:
            P[f"r{i}"]["marriage_allowance_relinquished"] = {year: PAR[year][5]}
        P[f"p{i}"] = {"age": {year: 40}}
        B[f"b{i}"] = {"members": [f"r{i}", f"p{i}"], "is_married": {year: True}}
        H[f"h{i}"] = {"members": [f"r{i}", f"p{i}"], "region": {year: region}}
    return Simulation(situation=dict(people=P, benunits=B, households=H), reform=reform)


CASES = [(2024, "SCOTLAND", False, None), (2025, "SCOTLAND", False, None), (2024, "SCOTLAND", True, None)]
OLD = [(y, "LONDON", c, None) for y in PAR for c in (False, True)] + [(2016, "SCOTLAND", False, None), (2024, "SCOTLAND", False, None), (2025, "SCOTLAND", False, None), (2026, "NORTHERN_IRELAND", False, 2000), (2026, "WALES", False, 0)]


@pytest.mark.parametrize("year,region,cut,DA", CASES)
def test_law(year, region, cut, DA):
    scot = region == "SCOTLAND"
    R = rows(year, 250, year + 7 * cut + 100 * scot, scot, cut)
    reform = None if DA is None else {"gov.hmrc.income_tax.allowances.dividend_allowance": {f"{year}-01-01.{year}-12-31": DA}}
    sim = build(year, R, cut, region, reform)
    m = sim.calculate("meets_marriage_allowance_income_conditions", year)[0::2]
    t = sim.calculate("income_tax", year).astype(float)[0::2]
    n = [0, 0, 0, 0]
    out = []
    for c, mm, tt in zip(R, m, t):
        best, got, at, old = solve(year, *c[:3], cut=cut, scot=scot, gift=c[3], pension=c[4], DA=DA)
        n[3] += old - best > 0.01
        if abs(tt - float(best)) > 0.01:
            n[0] += 1
            n[1] += at
            if not at or n[1] < 2:
                out.append(f"tax {c} model {tt:.3f} law {float(best):.3f} old reading {float(old):.3f} at limit {at}")
        elif mm != got:
            n[2] += 1
            out.append(f"meets {c} model {mm} law {got} tax {tt:.3f}")
    raise AssertionError(f"SUMMARY {year} {region} cut={cut} DA={DA}: tax differs {n[0]} (of which exactly at limit {n[1]}), only the answer differs {n[2]}, moved by the fix {n[3]} | " + " | ".join(out[:7]))


def test_debug():
    import policyengine_uk.utils.income_tax_allocation as ita
    out = []
    names = ("taxable_employment_income", "taxable_savings_interest_income", "taxable_dividend_income", "net_income", "allowances", "pension_contributions_relief", "received_allowances_savings_income", "received_allowances_dividend_income", "savings_allowance", "meets_marriage_allowance_income_conditions", "income_tax")
    for year, cut, R in (
        (2021, False, [(38717.22, 11225.81, 2000, 0, 1672.03), (38717.21, 11225.81, 2000, 0, 1672.03), (38717.23, 11225.81, 2000, 0, 1672.03), (38718.22, 11225.81, 2000, 0, 1672.03), (37045.19, 11225.81, 2000, 0, 0), (38717.22, 11225.81, 1999.99, 0, 1672.03), (38717.22, 11225, 2000, 0, 1672.03), (38717.22, 5000, 8225.81, 0, 1672.03)]),
        (2024, True, [(38692.43, 11877.55, 500.01, 80, 1169.39), (38692.43, 11877.55, 500, 80, 1169.39), (37523.04, 11877.55, 500.01, 80, 0), (37423.04, 11877.55, 500.01, 0, 0), (38692.43, 11877.55, 500.02, 80, 1169.39)]),
    ):
        sim = build(year, R, cut, "LONDON")
        for i, c in enumerate(R):
            e = solve(year, *c[:3], cut=cut, gift=c[3], pension=c[4])
            out.append(f"{year} {c}: law {float(e[0]):.3f} {e[1]}: " + ", ".join(f"{n[:22]}={float(sim.calculate(n, year)[2 * i])!r}" for n in names))
        if hasattr(ita, "_as_entered"):
            p = sim.persons if hasattr(sim, "persons") else sim.populations["person"]
            from policyengine_core.periods import period as P
            per = P(year); it = sim.tax_benefit_system.parameters(per).gov.hmrc.income_tax
            I = ita._inputs(p, per, it)
            out.append(f"inputs nil {I.get('rate_test_nil_rate_dividends')} old {I['old_order_meets_rate_test']} hide {I['can_hide_an_excess']} relief {I['marriage_allowance_reduction'] if 'marriage_allowance_reduction' in I else sorted(I)}")
            a, rec = ita._as_entered(p, per, it, I)
            out.append(f"recovered {rec} " + " ".join(f"{k}={[repr(float(x)) for x in np.asarray(a[k])[0:3:2]]}" for k in ("net_income", "allowances", "savings", "dividends", "relief", "pension", "gift")))
    raise AssertionError("SUMMARY debug\n" + "\n".join(out))
