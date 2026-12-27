"""Throwaway, not for merging: the law sheet against sums by hand from regulations 80A, 80B and 105."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import pytest
from zz_h1 import *
from zz_law import *
from policyengine_uk import Simulation
PM = Simulation(situation=dict(people={"a": {"age": {2024: 30}}})).tax_benefit_system.parameters
@pytest.mark.parametrize("year,income,arr,special,law", [
    (2024, 50000, HOME, False, 8610 - 3617),
    (2026, 50000, HOME, False, 9118 - 3822),  # 25,000 / 6.54 = 3,822.6
    (2026, 50000, HOME, True, 10757 - 4372 - 1089),  # 17,875 / 4.088 = 4,372.6; 7,125 / 6.54 = 1,089.4
    (2026, 30000, LON, True, 15415 - 1144),  # 5,000 / 4.37 = 1,144.2
])
def test_sheet(year, income, arr, special, law):
    assert loan(PM(f"{year}-06-01").gov.dfe.maintenance_loans, income, arr, special) == law
def P(age, pay=0, **k): return dict(age=age, employment_income=pay, **k)
E = {ARR: HOME}; NAE = "is_in_non_advanced_education"
fam = lambda **k: dict(f=P(48, 30000), m=P(46, 20000), **k)
R, O = "RENT_PRIVATELY", "OWNED_OUTRIGHT"; PP = "personal_pension_contributions"; SAV = "savings_interest_income"
CC = dict(is_parent=True, childcare_grant_full_time_student=True, childcare_grant_uses_qualifying_provider=True)
N = [
 ("sixth-former 19 in parents' unit, 26k", [dict(f=P(48, 26000), x=P(19, **{NAE: True})), dict(s=P(20, in_HE=True, **E))], R),
 ("the same in a unit of his own", [dict(f=P(48, 26000)), dict(x=P(19, **{NAE: True})), dict(s=P(20, in_HE=True, **E))], R),
 ("the same, one family, home entered, 43.5k", [dict(f=P(48, 21500), m=P(46, 22000), x=P(19, **{NAE: True}), s=P(20, in_HE=True, **E))], R),
 ("the same, 43.5k, own unit", [dict(f=P(48, 21500), m=P(46, 22000), s=P(20, in_HE=True, **E)), dict(x=P(19, **{NAE: True}))], R),
 ("idle brother 22 own unit, one family, 30k+20k", [fam(s=P(20, in_HE=True)), dict(x=P(22))], R),
 ("student brother 3,000 pay, own unit, 26k", [dict(f=P(48, 26000)), dict(x=P(22, 3000, in_HE=True)), dict(s=P(20, in_HE=True, **E))], R),
 ("student pay 8,000 and loss 8,000, 30k+20k", [fam(s=P(20, 8000, in_HE=True, trading_loss=8000))], R),
 ("self-support not entered, 23, parent 60 on 50k", [dict(f=P(60, 50000)), dict(s=P(23, in_HE=True, **E))], R),
 ("the same, entered", [dict(f=P(60, 50000)), dict(s=P(23, in_HE=True, **E, **{SELF: True}))], R),
 ("own baby, no is_parent", [fam(s=P(20, in_HE=True), b=P(1))], R),
 ("own baby, is_parent", [fam(s=P(20, in_HE=True, is_parent=True), b=P(1))], R),
 ("own twins, is_parent, own savings 28,000", [fam(s=P(20, in_HE=True, is_parent=True, **{SAV: 28000}), b=P(1), c=P(1))], R),
 ("child 5, parents 30k+20k, nothing entered", [fam(s=P(20, in_HE=True), b=P(5))], R),
 ("child 5, is_parent entered for the parents", [dict(f=P(48, 30000, is_parent=True), m=P(46, 20000, is_parent=True), s=P(20, in_HE=True), b=P(5))], R),
 ("child 6", [fam(s=P(20, in_HE=True), b=P(6))], R),
 ("pay 6,000, pension 300, 30k+20k", [fam(s=P(20, 6000, in_HE=True, **{PP: 300}))], R),
 ("rented, no entry, 50k, savings 30k, pension 3,600", [dict(f=P(48, 50000)), dict(s=P(20, in_HE=True, **{SAV: 30000, PP: 3600}))], R),
 ("student 26 in family of 50k", [fam(s=P(26, in_HE=True))], R),
 ("lone mother 20, own family, mother 48, no entry", [dict(f=P(48)), dict(s=P(20, in_HE=True, is_parent=True), b=P(1))], R),
 ("lone parent 50k, one family, no tenure", [dict(f=P(48, 50000), s=P(20, in_HE=True))], None),
 ("parent 48 on 28k, pension 2,500, home entered, rented", [dict(f=P(48, 28000, **{PP: 2500})), dict(s=P(20, in_HE=True, **E))], R),
 ("the same, owned", [dict(f=P(48, 28000, **{PP: 2500})), dict(s=P(20, in_HE=True, **E))], O),
 ("savings 3,600, pension 3,600, parent 25k, owned", [dict(f=P(48, 25000)), dict(s=P(20, in_HE=True, **{SAV: 3600, PP: 3600}))], O),
 ("supported idle brother 22 own unit, home entered, owned, 43.5k", [dict(f=P(48, 21500), m=P(46, 22000)), dict(x=P(22)), dict(s=P(20, in_HE=True, **E))], O),
 ("student brother in the family, no income, 30k+20k", [fam(s=P(20, in_HE=True), x=P(19, in_HE=True))], R),
 ("brother 22 with pay 20,000 in the family, 30k+20k", [fam(s=P(20, in_HE=True), x=P(22, 20000))], R),
 ("grandparents 30k, student of 26 with baby and pay 5,000", [dict(f=P(48, 30000), m=P(46), s=P(26, 5000, in_HE=True, is_parent=True), b=P(1))], R),
 ("self-support entered, 23, pay 5,000, parents 30k", [dict(f=P(48, 30000), m=P(46), s=P(23, 5000, in_HE=True, **{SELF: True}))], R),
 ("alone, 26, savings 30,000, pension 3,600", [dict(s=P(26, in_HE=True, **{SAV: 30000, PP: 3600}))], R),
 ("grandparents 50k, baby's care 4,000", [fam(s=P(20, in_HE=True, **CC), b=P(1, childcare_expenses=4000))], R),
 ("grandparents 50k, baby's care 1,000, sister 8 6,000", [fam(s=P(20, in_HE=True, **CC), b=P(1, childcare_expenses=1000), x=P(8, childcare_expenses=6000))], R),
 ("grandparents 50k, two own children, care 4,000 + 2,000", [fam(s=P(20, in_HE=True, **CC), b=P(1, childcare_expenses=4000), x=P(0, childcare_expenses=2000))], R),
 ("grandparents 28k, baby's care 1,000, sister 8 6,000", [dict(f=P(48, 28000), m=P(46), s=P(20, in_HE=True, **CC), b=P(1, childcare_expenses=1000), x=P(8, childcare_expenses=6000))], R),
 ("grandparents 15k, baby's care 1,000, sister 8 6,000", [dict(f=P(48, 15000), m=P(46), s=P(20, in_HE=True, **CC), b=P(1, childcare_expenses=1000), x=P(8, childcare_expenses=6000))], R),
]
def test_named():
    t = ["home | income main/head/reader's fix/now | loan | Childcare Grant | PLA"]; V = ("main", "head", "fix", "installed")
    for name, units, ten in N:
        rs = [results([dict(units=units, tenure=ten)], 2024, v) for v in V]; i = rs[0][1].index("0_s")
        t.append(f"{name} | " + " | ".join("/".join(f"{r[0][q][i]:.0f}" for r in rs) for q in (INC, "maintenance_loan", "childcare_grant", "parents_learning_allowance")))
    pytest.fail("\n" + "\n".join(t), pytrace=False)
def test_two_homes():
    one = dict(units=[fam(s=P(20, in_HE=True))], tenure=R); other = dict(units=[dict(f=P(60, 50000)), dict(s=P(20, in_HE=True, **E))], tenure=R)
    r, names, _ = results([one, other], 2024, "installed")
    pytest.fail(f"an entry in another home: {r['maintenance_loan'][names.index('0_s')]:.0f}", pytrace=False)
