import pytest
from fractions import Fraction as F
from policyengine_uk import Simulation, Scenario
from policyengine_uk.system import system
from policyengine_uk.tests.test_triple_lock_statutory_inputs import *

def run(changes, **a):
    s=pensioner_in_2032(changes, **a); return {v:round(amount_in_2032(s,v),2) for v in ("state_pension","new_state_pension","additional_state_pension","income_tax","pension_credit","guarantee_credit","household_net_income","personal_allowance")}

def test_show():
    out=[]
    for a in ({"state_pension_reported":286.15*52,"private_pension_income":5000},{"state_pension_reported":286.15*52},{"state_pension_reported":14892.8},{"state_pension_reported":230*52},{"state_pension_reported":0},{}):
        for c in (None,FULL_TRIPLE_LOCK): out.append((a,c is None,run(c,**a)))
    raise AssertionError("\nE   SHOW ".join(map(str,out)))

def test_reforms():
    out=[]; per="year:2030-01-01:100"; TL=TRIPLE_LOCK
    un={f"{INPUTS}.awe_total_pay_may_july": {"2029": 0.08, "2030": -0.04, "2031": 0.1},f"{INPUTS}.cpi_september": {"2029": 0.11, "2030": -0.02, "2031": 0.01}}
    R={"baseline":{},"active off":{f"{TL}.active":{per:False}},"active off + all":{f"{TL}.active":{per:False},f"{TL}.include_earnings":{per:True},f"{TL}.earnings_path_guarantee":{per:False},f"{TL}.minimum_rate":{per:.1}},
     "old freeze":{f"{TL}.include_earnings":{per:False},f"{TL}.include_inflation":{per:False},f"{TL}.minimum_rate":{per:0}},"full":FULL_TRIPLE_LOCK}
    for n,r in R.items():
        for u in ({},un):
            p=parameters_under({**r,**u}); out.append((n,bool(u),[uprating(p,y) for y in range(2027,2036)],[round(new_state_pension_weekly(p,y),4) for y in range(2027,2036)]))
    raise AssertionError("\nE   SHOW ".join(map(str,out)))

def test_unrounded():
    p=parameters_under({"gov.dwp.state_pension.weekly_rate_rounding":{"year:2027-01-01:100":0}})
    out=[]
    lvl=F(repr(new_state_pension_weekly(p,2026)))
    for y in range(2027,2075):
        lvl*=1+F(repr(round(uprating(p,y),4))); out.append(abs(float(lvl)-new_state_pension_weekly(p,y)))
    raise AssertionError("SHOW max diff %r at 2068 %r"%(max(out),new_state_pension_weekly(p,2068)))

def test_category_d():
    out=[]
    for c in ({},FULL_TRIPLE_LOCK):
        p=parameters_under(c); out.append([(y,round(p.gov.dwp.state_pension.category_d.amount(f"{y}-06-01"),4)) for y in range(2026,2036)])
    for c in (None,FULL_TRIPLE_LOCK):
        s=Simulation(situation={"people":{"person":{"age":{2032:98},"state_pension_use_assessed_category_d":{2032:True},"category_d_state_pension_assessed_conditions_met":{2032:True},"category_d_state_pension_assessed_basic":{2032:0},"category_d_state_pension_assessed_additional":{2032:0}}},"households":{"h":{"members":["person"],"region":{2032:"NORTH_EAST"},"tenure_type":{2032:"OWNED_OUTRIGHT"}}}},scenario=c and Scenario(parameter_changes=c,applied_before_data_load=True))
        out.append([(v,round(float(s.calculate(v,2032).sum()),2)) for v in ("category_d_state_pension","state_pension","pension_credit","household_net_income")])
    raise AssertionError("\nE   SHOW ".join(map(str,out)))
