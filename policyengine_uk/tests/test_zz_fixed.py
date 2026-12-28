"""Named homes for a check, on three versions. Prints its results and fails on purpose."""
import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import zz_ownthree as W
p = lambda age, pay=0, **k: dict(age=age, employment_income=pay, **k)
s = lambda age, pay=0, **k: p(age, pay, in_HE=True, _s=1, **k)
A = "maintenance_loan_living_arrangement"; HM = {A: "LIVING_WITH_PARENTS"}; AW = {A: "AWAY_OUTSIDE_LONDON"}
inc = lambda x: dict(maintenance_loan_household_income=x); sp = lambda x: dict(maintenance_loan_sponsor_income=x)
Yes, No = dict(is_claimant_or_partner=True), dict(is_claimant_or_partner=False); par = dict(is_parent=True)
tr = dict(travel_grant_clinical_placement=True, travel_grant_income_assessed_support=True, travel_grant_eligible_expenses=2500)
cc = dict(childcare_grant_full_time_student=True); pp = lambda age, x, **k: p(age, private_pension_income=x, **k)
C, PR, O = "RENT_FROM_COUNCIL", "RENT_PRIVATELY", None
R = []
def add(name, want, units, tenure=O, married=None, year=2024, **k): R.append((name, want, dict(units=units, tenure=tenure, married=married, year=year, **k)))

H_ = [p(50, 30000), p(48, 20000)]
for lab, x in (("no entry", {}), ("Away", AW), ("Away+sponsor 20000", {**AW, **sp(20000)}), ("Away+income 0", {**AW, **inc(0)}), ("Away+income 20000", {**AW, **inc(20000)})):
    add(f"A1 partner's parents 50000, partner 15000, own parents 20000 elsewhere: {lab}", "law 10227", [H_, [p(23, 15000), s(22, **x)]], O, [True, False])
add("A1 married", "law 10227", [H_, [p(23, 15000), s(22)]], O, [True, True]); add("A1 no is_married", "", [H_, [p(23, 15000), s(22)]]); add("A1 no is_married, Away", "law 10227", [H_, [p(23, 15000), s(22, **AW)]])
for lab, x in (("no entry", {}), ("Away", AW), ("Away+sponsor 50000", {**AW, **sp(50000)})):
    add(f"A2 partner's parents 80000, own 50000: {lab}", "law 6573", [[p(50, 50000), p(48, 30000)], [p(23, 15000), s(22, 8000, **x)]], C, [True, False])
add("A3 council, no entry of tenure, parents of partner on 25000", "law 10227", [[p(50, 25000)], [p(23, 15000), s(22)]], O, [False, False])
B1 = lambda y=None, k=None: [[p(40, 14000, **(Yes if k else {})), p(22, 18000, **(No if k else {})), s(19, 6000, **(No if k else {}))]]
add("B1 mother 40 on 14000, brother 22 on 18000, student 19", "law 8610", B1()); add("B1 is_married False", "law 8610", B1(), O, [False]); add("B1 roles", "law 8610", B1(k=1))
add("B2 mother 43 on 30000, student 26 on 8000", "law 8610", [[p(43, 30000), s(26, 8000)]]); add("B2 is_married False", "law 8610", [[p(43, 30000), s(26, 8000)]], O, [False]); add("B2 roles", "law 8610", [[p(43, 30000, **Yes), s(26, 8000, **No)]])
add("B3 mother 38, student 20, brother 8, False", "law 8050", [[p(38, 30000), s(20, 8000), p(8)]], O, [False])
for a in (34, 35, 36): add(f"C1 parent {a} on 45000, student 20 on 30000, council", "law 5716", [[p(a, 45000)], [s(20, 30000)]], C); add(f"C1 parent {a}, no tenure", "law 5716", [[p(a, 45000)], [s(20, 30000)]])
add("D1 brother 34 no pay, father 55, student 19", "", [[p(55, 45000), p(34), s(19, 8000)]]); add("D2 step-parent 54/40, student 22", "law 4993", [[p(54, 30000), p(40, 20000), s(22, 8000)]])
add("D3 step-parent 33, student 19 + sister 12", "law 5156", [[p(40, 30000), p(33, 20000), p(12), s(19, 8000)]]); add("D4 couple 30/28 not married + student brother 19 (no parents)", "", [[p(36, 30000), p(30, 20000), s(19, 8000)]])
add("D5 student 24 + unmarried partner 23, in student's lone mother's home", "law 7887", [[p(50, 30000)], [p(23, 20000), s(24, 8000)]], C, [False, False])
def test_fixed(tmp_path):
    H = []
    for i, (n, w, h) in enumerate(R):
        flat = [q for u in h["units"] for q in u]; H.append(dict(h, alone=i, s=next(j for j, q in enumerate(flat) if q.get("_s"))))
    X = W.three(tmp_path, H); out = ["name | wanted | main | pushed | now: loan income travel pla ccg residence"]
    for i, (n, w, h) in enumerate(R):
        k = lambda v: "/".join(f"{z:g}" if isinstance(z, float) else str(z) for z in X[v][i] if z != 0 or n[:3] == "REV")
        out.append(f"{n} | {w} | {k('main')} | {k('pushed')} | {k('now')}")
    half = (len(out) + 1) // 2
    pytest.fail("\n".join(f"{a}   ##   {b}" for a, b in zip(out[:half], out[half:] + [""])), pytrace=False)
