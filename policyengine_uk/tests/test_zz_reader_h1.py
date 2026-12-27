"""Throwaway comparison, not for merging."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import pytest
from zz_h1 import *
from policyengine_uk import Simulation
ONHEAD = SELF in Simulation(situation=dict(people={"a": {"age": {2024: 30}}})).tax_benefit_system.variables
def p(age, pay=None, **k):
    d = dict(age=age, **k)
    if pay is not None: d["employment_income"] = pay
    return d
def S(age=20, pay=None, **k): return p(age, pay, in_HE=True, **k)
E = {ARR: HOME}; A = {ARR: OUT}
R, O = "RENT_PRIVATELY", "OWNED_OUTRIGHT"
PP, EP, SAV, DIV = "personal_pension_contributions", "employee_pension_contributions", "savings_interest_income", "dividend_income"
NAE = "is_in_non_advanced_education"
F = dict(childcare_grant_full_time_student=True, **{'travel_grant_abroad_placement': True, 'travel_grant_eligible_expenses': 3000})
TG = dict(travel_grant_abroad_placement=True, travel_grant_eligible_expenses=3000)
C = lambda d, v: dict(d, is_claimant_or_partner=v)
fam = lambda s, *more: dict(f=p(48, 30000), m=p(46, 20000), s=s, **(more[0] if more else {}))
# name, units, tenure, law loan (hand)
N = [
 ("M1 gps 28k+0, stud mum 26 no pay + baby", [dict(f=p(48,28000), m=p(46,0), s=S(26,is_parent=True), b=p(1))], R, 10158),
 ("M2 gps 30k+20k, stud mum 26 + baby", [dict(f=p(48,30000), m=p(46,20000), s=S(26,is_parent=True), b=p(1))], R, 10158),
 ("M3 two students, own units, entered, mother 26k", [dict(f=p(48,26000)), dict(k=S(21,**E)), dict(s=S(20,**E))], R, 8610),
 ("M4 sib 19 in HE in parents' unit, entered, mother 26k", [dict(f=p(48,26000), k=S(19)), dict(s=S(20,**E))], R, 8610),
 ("M5 sib 19 no school no income, mother 26k", [dict(f=p(48,26000), k=p(19)), dict(s=S(20,**E))], R, 8610),
 ("M6 lone parent 28k + stud 23 SELF pay5k one unit", [dict(f=p(48,28000), s=S(23,5000,**{SELF:True}))], R, 8610),
 ("M7 A1 with SELF", [dict(f=p(60,50000)), dict(s=S(23,**E,**{SELF:True}))], R, 8610),
 ("M8 A1 with SELF + pay 30k", [dict(f=p(60,50000)), dict(s=S(23,30000,**E,**{SELF:True}))], R, 8610),
 ("M9 fam 50k + sibling 1, is_parent entered on parents", [dict(f=p(48,30000,is_parent=True), m=p(46,20000,is_parent=True), s=S(20), k=p(1))], R, 5156),
 ("M10 fam 50k + sibling 6 stud 20, nothing entered", [fam(S(20), dict(k=p(6)))], R, 5156),
 ("P0 rent sep home par60 25k sav3600 SIPP3600", [dict(f=p(60,25000)), dict(s=S(20,**{SAV:3600,PP:3600},**E))], R, 8610),
 ("L1a rent sep NO entry par48 50k sav30k SIPP3600", [dict(f=p(48,50000)), dict(s=S(20,**{SAV:30000,PP:3600}))], R, 3790),
 ("L1a' same, entered AWAY", [dict(f=p(48,50000)), dict(s=S(20,**{SAV:30000,PP:3600},**A))], R, 4767),
 ("L1b rent sep NO entry par60 50k div30k SIPP3600", [dict(f=p(60,50000)), dict(s=S(20,**{DIV:30000,PP:3600}))], R, 3790),
 ("L1c rent sep NO entry par48 50k PAY30k EP1200", [dict(f=p(48,50000)), dict(s=S(22,30000,**{EP:1200}))], R, 4993),
 ("L2a own sep par48 40k loss10k; stud pay6k PP300", [dict(f=p(48,40000,trading_loss=10000)), dict(s=S(20,6000,**{PP:300}))], O, 8610-2170),
 ("L2b own sep par48 40k loss10k; stud sav1000 PP300", [dict(f=p(48,40000,trading_loss=10000)), dict(s=S(20,**{SAV:1000,PP:300}))], O, 8610-int(15700/6.91)),
 ("L3 alone 26 sav30k loss4k PP2000", [dict(s=S(26,**{SAV:30000,PP:2000},trading_loss=4000))], R, 10227-int(3000/6.84)),
 ("L5a in fam 50k, stud pay6k PP300", [fam(S(20,6000,**{PP:300}))], R, 4993),
 ("L5b in fam 50k, stud pay6k EP300", [fam(S(20,6000,**{EP:300}))], R, 4993),
 ("L5c in fam 50k, stud 22 pay12k EP288", [fam(S(22,12000,**{EP:288}))], R, 4993),
 ("L6a gps 28k+0, stud mum pay5k + baby", [dict(f=p(48,28000), m=p(46,0), s=S(20,5000,is_parent=True), b=p(1))], R, 10158),
 ("L6b gps 30k+20k, stud mum pay5k + baby", [dict(f=p(48,30000), m=p(46,20000), s=S(20,5000,is_parent=True), b=p(1))], R, 10158),
 ("L6c gps 28k+0, stud mum no pay + baby", [dict(f=p(48,28000), m=p(46,0), s=S(20,is_parent=True), b=p(1))], R, 10158),
 ("L6d fam 30k+0 stud 23 pay5k SELF", [dict(f=p(48,30000), m=p(46,0), s=S(23,5000,**{SELF:True}))], R, 8610),
 ("L6e fam 30k+20k stud 23 SELF no pay", [fam(S(23,**{SELF:True}))], R, 8610),
 ("L6f lone par 50k + stud 23 SELF one unit", [dict(f=p(48,50000), s=S(23,**{SELF:True}))], R, 8610),
 ("L6g own sep par48 50k stud 23 SELF", [dict(f=p(48,50000)), dict(s=S(23,**{SELF:True}))], O, 8610),
 ("L6h own sep par48 50k stud 23 SELF pay5k", [dict(f=p(48,50000)), dict(s=S(23,5000,**{SELF:True}))], O, 8610),
 ("A1 rent sep home par60 50k stud23, self not entered", [dict(f=p(60,50000)), dict(s=S(23,**E))], R, 8610),
 ("A2 own baby no flag", [fam(S(20), dict(b=p(1)))], R, 10158),
 ("A3 sib20 supported", [dict(f=p(45,26000), k=p(20,**{NAE:True})), dict(s=S(20,**E))], R, 8610),
 ("C1 one gran 48 40k + stud mum + baby, no roles", [dict(f=p(48,40000), s=S(20,is_parent=True), b=p(1))], R, 10158),
 ("C2 same with roles", [dict(f=C(p(48,40000),True), s=C(S(20,is_parent=True),False), b=C(p(1),False))], R, 10158),
 ("C3 twins babies", [fam(S(20,is_parent=True), dict(b=p(1), c=p(1)))], R, 10158),
 ("C4 child exactly 15 younger", [fam(S(21,is_parent=True), dict(b=p(6)))], R, 10158),
 ("C5 child 14 younger", [fam(S(20,is_parent=True), dict(b=p(6)))], R, 10158),
 ("C6 partner 22 40k in fam", [dict(f=p(48,30000), m=p(46,20000), q=p(22,40000), s=S(20,is_parent=True), b=p(1))], R, 10158),
 ("C7 great-gran 70, gran 48", [dict(g=p(70,private_pension_income=15000), f=p(48,40000), s=S(20,is_parent=True), b=p(1))], R, 10158),
 ("C8 grans 34 & 60", [dict(g=p(60,30000), f=p(34,30000), s=S(20,is_parent=True), b=p(1))], R, 10158),
 ("C9 student with is_parent, baby in sep unit from gps", [dict(f=p(48,30000), m=p(46,20000)), dict(s=S(20,is_parent=True), b=p(1))], R, 10158),
]
# grants with childcare: law of the student's own child only
CCN = [
 ("G1 gps 50k, mum20, baby cc 4000", [fam(S(20,is_parent=True,**F), dict(b=p(1,childcare_expenses=4000)))], "PLA 2024 rate, CCG .85x4000=3400"),
 ("G2 + sibling 8 cc 6000", [fam(S(20,is_parent=True,**F), dict(b=p(1,childcare_expenses=1000), k=p(8,childcare_expenses=6000)))], "CCG 850"),
 ("G3 gps 28k + sibling 8 cc 6000", [dict(f=p(48,28000), m=p(46,0), s=S(20,is_parent=True,**F), b=p(1,childcare_expenses=1000), k=p(8,childcare_expenses=6000))], "CCG 850"),
 ("G4 gps 15k + sibling 8 cc 6000", [dict(f=p(48,15000), m=p(46,0), s=S(20,is_parent=True,**F), b=p(1,childcare_expenses=1000), k=p(8,childcare_expenses=6000))], "CCG 850"),
 ("G5 sep unit mum 20 + baby cc 4000", [dict(f=p(48,50000)), dict(s=S(20,is_parent=True,**F), b=p(1,childcare_expenses=4000))], "CCG 3400"),
]
VER = ("main", "installed", "fix") if ONHEAD else ("installed",)
def row(units, ten, extra=()):
    out = []
    for v in VER:
        r, names, sim = results([dict(units=units, tenure=ten)], 2024, v, extra)
        out.append((r, names.index("0_s")))
    return out
def test_named():
    t = ["home | income main/head/fix | loan main/head/fix | law"]
    for name, units, ten, law in N:
        o = row(units, ten); L = [r["maintenance_loan"][i] for r, i in o]
        t.append(f"{name} | " + "/".join(f"{r[INC][i]:.0f}" for r, i in o) + " | " + "/".join(f"{x:.0f}" for x in L) + f" | {law} | " + "".join(r["arr"][i][0:6:5] + " " for r, i in o) + (" FURTHER" if abs(L[-1]-law) > abs(L[0]-law)+.5 else ""))
    pytest.fail("\n" + "\n".join(t), pytrace=False)
def test_grants():
    t = ["home | CCG main/head/fix | PLA | TG | law"]
    for name, units, law in CCN:
        o = row(units, R)
        t.append(f"{name} | " + " | ".join("/".join(f"{r[v][i]:.0f}" for r, i in o) for v in ("childcare_grant", "parents_learning_allowance", "travel_grant")) + f" | {law}")
    pytest.fail("\n" + "\n".join(t), pytrace=False)
