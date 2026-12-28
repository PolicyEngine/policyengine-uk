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
# the outside review
for a in (16, 18, 20, 21): add(f"REV1 child {a}", "ccg 0", [[p(65, 50000), p(62), s(38, **par, **cc), p(a), p(8, childcare_expenses=6000)]], C, [True])
add("REV2 unmarried 22", "4993 tr 1029", [[p(50, 50000), p(48)], [p(23, 25000), s(22, 15000, **tr)]], C, [True, False])
add("REV2 married 22", "8610", [[p(50, 50000), p(48)], [p(23, 25000), s(22, 15000, **tr)]], C, [True, True])
for a in (33, 34, 35, 38, 39): add(f"REV3 brother {a}", "7887", [[p(55, 30000), p(52), p(a, 5000), s(19, 8000)]], C)
add("REV3 roles", "7887", [[p(55, 30000, **Yes), p(52, **Yes), p(34, 5000, **No), s(19, 8000, **No)]], C)
add("REV4 spouse no award", "7304", [[s(30), p(32, 45000, in_HE=True)]], C); add("REV4 income 45000", "7304", [[s(30, **inc(45000)), p(32, 45000, in_HE=True)]], C)
add("REV5 parent 71", "5716", [[p(71, 45000)], [s(20, 30000)]], C); add("REV5 sponsor+home", "5716", [[p(71, 45000)], [s(20, 30000, **sp(45000), **HM)]], C)
add("REV6 mother 38+child 8", "8050", [[p(38, 30000, **par), s(20, 8000), p(8)]], C, [False]); add("REV6 34/19", "7887", [[p(34, 30000), s(19, 8000)]], C); add("REV6 34/19 not married", "7887", [[p(34, 30000), s(19, 8000)]], C, [False])
add("REV7 PLA+CCG", "pla 1963 ccg 3400", [[p(58, 50000), p(56), s(34, **par, **cc), p(4, childcare_expenses=4000)]], C)
add("REV step-parent 40/33/19", "4993", [[p(40, 30000), p(33, 20000), s(19, 8000)]], C)
add("REV w1", "4993", [[p(48, 30000), p(46, 20000), s(19, 8000)]], C); add("REV w1 apart", "4993", [[p(48, 30000), p(46, 20000)], [s(19, 8000)]], C)
add("REV w2 25,006.91", "8609", [[p(48, 25006.91), p(46), s(19, 8000)]], C); add("REV w3", "9789", [[s(30), p(32, 30000, personal_pension_contributions=2000)]], C)
# rows of the limits table: before / now / law, then the entries
f, m = p(48, 30000), p(46, 20000); g66, g64 = pp(66, 9000), p(64)
add("L1 let", "9497 10227 5716", [[p(50, 45000)], [s(20, 30000)]], PR); add("L1e", "=5716", [[p(50, 45000)], [s(20, 30000, **HM)]], PR)
add("L2 elsewhere", "9497 10227 6573", [[s(20, 30000)]]); add("L2e", "=6573", [[s(20, 30000, **sp(50000))]])
add("L3 cohab elsewhere", "6573 10227 6573", [[p(23, 30000), s(22, 20000)]], O, [False]); add("L3e", "=6573", [[p(23, 30000), s(22, 20000, **sp(50000))]], O, [False])
add("L4 71", "9497 10227 5716", [[p(71, 45000)], [s(20, 30000)]]); add("L4 14 older", "- 10227 5716", [[p(34, 45000)], [s(20, 30000)]]); add("L4e 14 older", "=5716", [[p(34, 45000)], [s(20, 30000, **sp(45000), **HM)]])
add("L5 two families", "7887 8610 5716", [[p(50, 45000)], [p(36, 20000)], [s(20, 10000, **HM)]]); add("L5e", "=5716", [[p(50, 45000)], [p(36, 20000)], [s(20, 10000, **HM, **sp(45000))]])
add("L6 release", "8035 10227 8035", [[p(32, 25000), s(30, 15000)]]); add("L6e", "=8035", [[p(32, 25000), s(30, 15000, **inc(40000))]])
add("L7 self", "10227 4993 8610", [[p(60, 50000)], [s(23)]], C); add("L7e", "=8610", [[p(60, 50000)], [s(23, maintenance_loan_self_supported=True)]], C)
add("L8 baby", "6573 5156 10158", [[f, m, p(1), s(20)]]); add("L8e", "=10158", [[f, m, p(1), s(20, **par)]])
add("L9 partner's parents", "10227 8610 10227", [[f, m], [p(23, 15000), s(22)]]); add("L9e", "=10227", [[f, m], [p(23, 15000), s(22, **AW)]])
add("L10 26 couple", "7742 8912 7308", [[f, m], [p(27, 34000), s(26, 8000)]]); add("L10e", "=7308", [[f, m], [p(27, 34000), s(26, 8000, **HM)]])
add("L11 moved in", "10227 8610 10227", [[p(60)], [s(30)]], C); add("L11e", "=10227", [[p(60)], [s(30, **AW)]], C)
add("L12 landlord", "10227 5716 10227", [[p(60, 45000)], [s(20)]]); add("L12e", "=10227", [[p(60, 45000)], [s(20, rent_paid_as_lodger=6000)]])
add("L13 unrelated", "10227 5716 10227", [[p(60, 45000)], [s(20)]], C); add("L13e", "=10227", [[p(60, 45000)], [s(20, **AW, **inc(0))]], C)
add("L14 38/20/8", "8327 9662 8050", [[p(38, 30000), s(20, 8000), p(8)]]); add("L14e married", "=8050", [[p(38, 30000), s(20, 8000), p(8)]], O, [False]); add("L14e roles", "=8050", [[p(38, 30000, **Yes), s(20, 8000, **No), p(8, **No)]])
add("L15 father 55 brother 36", "7596 7163 7887", [[p(55, 30000), p(36, 5000), s(19, 8000)]]); add("L15e", "=7887", [[p(55, 30000, **Yes), p(36, 5000, **No), s(19, 8000, **No)]])
add("L16 48/26", "5716 8610 7304", [[p(48, 45000), s(26)]]); add("L16e", "=7304", [[p(48, 45000, **Yes), s(26, **Yes)]])
add("L17 40/22 cohab", "7304 5716 6573", [[p(40, 45000), s(22)]], O, [False]); add("L17e", "=6573", [[p(40, 45000), s(22, **sp(50000), **AW)]], O, [False])
add("L18 head", "9497 10227 4993", [[f, m], [s(20, 30000, is_household_head=True)]]); add("L18e", "=4993", [[f, m], [s(20, 30000, is_household_head=True, **HM)]])
el = dict(maintenance_loan_eligible=True, _s=1); add("L19 eligible", "5403 6573 4993", [[f, m, p(20, 8000, **el)]]); add("L19e", "=4993", [[f, m, p(20, 8000, **el, **HM)]])
add("L20 62/40", "5403 6573 4993", [[p(62, 20000), p(40, 30000), s(19, 8000)]]); add("L20e", "=4993", [[p(62, 20000, **Yes), p(40, 30000, **Yes), s(19, 8000, **No)]])
add("L21 51/35", "5403 6573 4993", [[p(51, 30000, **par), p(35, 20000), s(19, 8000)]]); add("L21e", "=4993", [[p(51, 30000, **par), p(35, 20000, **par), s(19, 8000)]])
add("L22 54/33", "3790 7887 4993", [[p(54, 30000, **par), p(33, 20000), s(19, 8000)]]); add("L22e", "=4993", [[p(54, 30000, **Yes), p(33, 20000, **Yes), s(19, 8000, **No)]])
add("L23 57/36 apart", "4993 7887 4993", [[p(57, 30000), p(36, 20000)], [s(24)]]); add("L23e", "=4993", [[p(57, 30000, **Yes), p(36, 20000, **Yes)], [s(24, **Yes)]])
add("L24 brother 39", "7596 8766 7887", [[p(60, 30000), p(58), p(39, 5000), s(19, 8000)]]); add("L24e", "=7887", [[p(60, 30000, **Yes), p(58, **Yes), p(39, 5000, **No), s(19, 8000, **No)]])
add("L25 mother 37 gen3", "5988 8610 5716", [[pp(58, 9000), p(56), p(37, 45000), s(19)]]); add("L25e", "=5716", [[pp(58, 9000, **No), p(56, **No), p(37, 45000, **Yes), s(19, **No)]])
two = [g66, g64, p(32, 45000, **par), p(5), p(2)]; add("L26 couple two kids", "5988 5881 6055", [two + [s(30, **par)]]); add("L26e", "=6055", [two + [s(30, **par, **inc(42740))]])
add("L27 one, unflagged", "5988 10158 5881", [[g66, g64, p(32, 45000), p(2), s(30, **par)]]); add("L27e", "=5881", [[g66, g64, p(32, 45000, **par), p(2), s(30, **par)]]); add("L27e2", "=5881", [[g66, g64, p(32, 45000), p(2), s(30, **par, **inc(43870))]])
add("L28 sister+child", "5988 5881 10158", [two + [s(30, **par)]]); add("L28e", "=10158", [two + [s(30, **par, **inc(0))]])
add("L29 sister 24", "4767 5842 4993", [[f, m, p(24, 5000, **par), p(3), s(20, 8000)]]); add("L29e", "=4993", [[f, m, s(20, 8000)], [p(24, 5000, **par), p(3)]])
add("L30 brother 2500", "5915 5861 6024", [[p(48, 31000), p(46, 13000), p(20, 2500), s(21, 8000)]]); add("L30e", "=6024", [[p(48, 31000), p(46, 13000), p(20, 2500), s(21, 8000, **inc(42870))]])
add("L31 no award", "7304 7469 7304", [[p(32, 45000, in_HE=True), s(30)]]); add("L32 terms", "10227 8610 9688", [[p(48, 15000), p(46, 10000), s(20)]]); add("L32e", "=9688", [[p(48, 15000), p(46, 10000), s(20, maintenance_loan=9688)]])
# does "the same for any lone parent ..." hold, with is_married entered as false?
add("Q1 mother 40, brother 22 works, student 19, no entry", "law 7887", [[p(40, 30000), p(22, 12000), s(19, 8000)]]); add("Q1 is_married False", "law 7887", [[p(40, 30000), p(22, 12000), s(19, 8000)]], O, [False])
add("Q1 roles", "law 7887", [[p(40, 30000, **Yes), p(22, 12000, **No), s(19, 8000, **No)]])
add("Q2 mother 43, student 26, no entry", "law 8610", [[p(43, 30000), s(26, 8000)]]); add("Q2 is_married False", "law 8610", [[p(43, 30000), s(26, 8000)]], O, [False]); add("Q2 roles", "law 8610", [[p(43, 30000, **Yes), s(26, 8000, **No)]])
add("Q3 mother 38, twins 20, no entry", "law 8050", [[p(38, 30000), dict(age=20, in_HE=True), s(20, 8000)]]); add("Q3 is_married False", "law 8050", [[p(38, 30000), dict(age=20, in_HE=True), s(20, 8000)]], O, [False])
add("Q3b other twin", "law 8050", [[p(38, 30000), s(20, 8000), dict(age=20, in_HE=True)]], O, [False])
add("Q4 mother 40 gen3 flagged", "law 5716", [[pp(62, 9000), p(60), p(37, 45000, **par), s(19)]]); add("Q5 lone 34/19 unmarried + brother 17", "law 8050", [[p(34, 30000), p(17), s(19, 8000)]], O, [False])
add("Q6 PLA brother 20 no pay", "pla 1963 ccg 3400", [[p(58, 50000), p(56), p(18), s(34, **par, **cc), p(4, childcare_expenses=4000)]]); add("Q7 PLA brother 20 works", "pla 1963 ccg 3400", [[p(58, 50000), p(56), p(20, 20000), s(38, **par, **cc), p(4, childcare_expenses=4000)]])
add("Q8 sponsor 0 entered", "law 10227", [[s(20, 30000, **sp(0))]]); add("Q9 sponsor entered, 26", "law 10227", [[s(26, 30000, **sp(50000))]]); add("Q10 sponsor entered, parents in home", "law 4993", [[f, m, s(20, 8000, **sp(50000))]]); add("Q11 sponsor negative", "law 10227", [[s(20, 30000, **sp(-5))]])
add("Q12 cohab u25 + child", "law 10793? own 0", [[p(23, 40000, **par), s(22, **par), p(1)]], O, [False]); add("Q13 care leaver cohab", "law 10227", [[p(23, 40000), s(22, maintenance_loan_care_leaver=True)]], O, [False])
add("B sister 10", "5403 5156 5156", [[f, m, p(10), s(19, 8000)]]); add("B 26", "6573 8610 8610", [[f, m, s(26)]]); add("B 2105", "9920 10227 10227", [[p(32, 25000), s(30, 2105)]]); add("B 60 owns", "10227 5716 5716", [[p(60, 45000)], [s(20)]], "OWNED_OUTRIGHT")
add("B mother studies", "10227 8610 8610", [[p(48, 26000, in_HE=True)], [s(20)]]); add("B relief", "6134 5842 5842", [[p(32, 45000, dividend_income=10000, deficiency_relief=10000), s(30, 8000)]]); add("B gen3 couple", "5988 5881 5881", [[g66, g64, p(32, 45000, **par), p(2), s(30, **par)]])
add("B council apart", "10227 4993 4993", [[f, m], [s(19)]], C); add("B apart own", "3835 4993 4993", [[f, m], [s(19, 8000)]]); add("B profits", "- 9350 10227", [[p(32, 25000), s(30, self_employment_income=6000)]])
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
