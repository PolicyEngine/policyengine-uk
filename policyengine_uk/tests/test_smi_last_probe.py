import time, warnings
import numpy as np
from policyengine_uk import Simulation
L="support_for_mortgage_interest_loan"; E="support_for_mortgage_interest_eligible"
K=L+"_capital"; I="support_for_mortgage_interest_insurance_payments"; M="support_for_mortgage_interest_months_on_benefit"
D="support_for_mortgage_interest_non_dependant_deductions"
def sim(homes,year,reform=None):
    P,B,H={}, {}, {}
    for h,home in enumerate(homes):
        ids=[]
        for f,(bu,members) in enumerate(home):
            m=[]
            for i,pp in enumerate(members):
                n=f"p{h}_{f}_{i}"; P[n]={k:{year:v} for k,v in pp.items()}; m.append(n)
            ids+=m; B[f"b{h}_{f}"]={"members":m,**{k:{year:v} for k,v in bu.items()}}
        H[f"h{h}"]={"members":ids,"tenure_type":{year:"OWNED_WITH_MORTGAGE"}}
    return Simulation(situation={"people":P,"benunits":B,"households":H},reform=reform)
def out(homes,year,reform=None):
    s=sim(homes,year,reform); return [np.round(np.asarray(s.calculate(v,year),float),3).tolist() for v in (D,L,E)]
def test_probe():
    rows=[]
    uc=lambda **k:[({"would_claim_uc":True,**k},[{"age":40}])]
    inf=float("inf")
    cases=[uc(**{K:v}) for v in (inf,-5.,.13,.14,0,199_999.99,200_000.01)]+[uc(**{K:1e5,I:v}) for v in (inf,-5.,3660,3659.99,70.384)]+[uc(**{K:1e5,M:v}) for v in (-3.,1/3,2.55,inf)]
    with warnings.catch_warnings():
        warnings.simplefilter("error",RuntimeWarning)
        rows.append(("uc",out(cases,2026)))
        pc={"age":75,"private_pension_income":5000.}; own=lambda **k:({K:1e5,**k},[pc])
        homes=[
          [own(),({},[{"age":78,"private_pension_income":2e4}])],
          [({},[{"age":78,"private_pension_income":2e4}]),own()],
          [own(),({},[{"age":78,"private_pension_income":2e3}])],
          [own(),({"liable_for_share_of_household_rent":True},[{"age":30}])],
          [own(liable_for_share_of_household_rent=True),({},[{"age":78,"private_pension_income":2e4}])],
          [own(),({},[{"age":78,"private_pension_income":2e4,"rent_paid_as_lodger":4000.,"householder_relationship":"CLOSE_RELATIVE"}])],
          [own(),({},[{"age":78,"private_pension_income":2e4,"rent_paid_as_lodger":4000.}])],
          [({K:inf},[pc]),({K:1e5},[{**pc,"age":77}]),({},[{"age":30}])],
          [({K:1e5},[{**pc,"attendance_allowance":5000.}]),({},[{"age":30}])],
          [own(),({},[{"age":40},{"age":41},{"age":3}])],
          [own(),({},[{"age":17}])],
          [({},[pc]),({},[{"age":30}])],
        ]
        rows.append(("homes",out(homes,2026)))
        for y in (2017,2018,2023,2030): rows.append((y,out(homes[:3],y)))
    t=time.time(); n=20000
    s=sim([uc(**{K:1000.+i}) for i in range(2)],2026)
    from policyengine_uk.variables.gov.dwp.support_for_mortgage_interest.support_for_mortgage_interest_loan import as_fractions, nearest_penny
    x=as_fractions(np.arange(n)+.25)
    for _ in range(12): x=np.maximum(0,x*3/7-1)
    nearest_penny(x); rows.append(("seconds",round(time.time()-t,2)))
    big={"gov.dwp.support_for_mortgage_interest.capital_limit.higher":{"2020-01-01.2100-12-31":9e6}}
    debts=np.random.default_rng(1).integers(4e8,8e8,300)/100
    a=np.asarray(sim([uc(**{K:float(d)}) for d in debts],2026,big).calculate(L,2026),float)
    b=np.asarray(sim([uc(**{K:float(d),I:float(v)}) for d,v in zip(debts,a)],2026,big).calculate(L,2026),float)
    rows.append(("big",a.min(),a.max(),b.max()))
    raise AssertionError("\n"+"\n".join(map(str,rows)))
