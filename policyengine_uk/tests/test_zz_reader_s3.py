import base64
import json
import random
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

LA = "is_looked_after_by_local_authority"
DEP = "is_dependent_child_for_student_support"
REG = ["LONDON", "NORTH_WEST", "LONDON", "SOUTH_EAST"]
OUT = [
    "household_net_income", "household_benefits", "household_tax", "universal_credit", "uc_childcare_element",
    "childcare_grant", "parents_learning_allowance", "tax_free_childcare", "WTC_childcare_element", "working_tax_credit",
    "child_tax_credit", "housing_benefit", "council_tax_benefit", "council_tax_reduction_working_age_childcare_deduction",
    "scottish_child_payment", "best_start_grant", "best_start_foods", "cost_of_living_support_payment", "winter_fuel_allowance",
    "northern_ireland_energy_payment", "income_tax", "uc_benefit_cap_reduction", "pension_credit", "healthy_start_vouchers_in_income",
    "council_tax_reduction_working_age_has_universal_credit", "maintenance_loan",
]


def edu(age, student):
    if student:
        return "TERTIARY"
    for top, e in [(4, "PRE_PRIMARY"), (7, "NOT_COMPLETED_PRIMARY"), (11, "PRIMARY"), (14, "LOWER_SECONDARY"), (16, "UPPER_SECONDARY"), (18, "POST_SECONDARY")]:
        if age < top:
            return e
    return "NOT_IN_EDUCATION"


def family(r, y):
    couple = r.random() < 0.6
    base = r.choice([19, 24, 30, 35, 42])
    people = []
    for j in range(1 + couple):
        a = max(18, base + (r.choice([-4, 0, 3]) if j else 0))
        st = r.random() < 0.85 or j == 0
        f = dict(age=a, is_claimant_or_partner=True, is_parent=True,
                 employment_income=r.choice([0, 1, 1907, 3600, 6000, 9000, 14000, 18000]),
                 weekly_hours=r.choice([0, 10, 16, 24]), current_education=edu(a, st), childcare_grant_full_time_student=st)
        if r.random() < 0.08:
            f["childcare_expenses"] = r.choice([-300, 700, 5200, 26000])
        people.append((f, "adult"))
    kinds = r.choice([["own", "foster"], ["own", "foster"], ["own", "foster", "foster"], ["kin", "kinLA"], ["foster"], ["own", "own", "foster"], ["adopt", "foster"], ["own", "older", "foster"]])
    for kind in kinds:
        old = kind == "older"
        kind = "own" if old else kind
        a = r.choice([16, 17]) if old else r.choice([0, 1, 3, 5, 6, 8, 11, 14, 15, 16])
        fos = kind in ("foster", "kinLA")
        f = dict(age=a, is_claimant_or_partner=False, is_parent=False, current_education=edu(a, False), childcare_grant_full_time_student=False,
                 childcare_expenses=r.choice([0, 1, 2600, 5200, 9999.99, 20800, 24210] if fos else [0, 0, 0, 0, -50, 0.01, 1, 5200, 20800]))
        if a in (15, 16, 17):
            md = r.choice([1007, 401, 406, 801, 831, 901, 902, 905, 1006])
            f["date_of_birth"] = (y - a - (1 if md > 1006 else 0)) * 10000 + md
        if r.random() < 0.2:
            f["childcare_grant_child_has_special_educational_needs"] = True
        if fos:
            f[LA] = True
        if kind == "adopt":
            f["is_placed_for_adoption"] = True
        people.append((f, kind))
    b = dict(would_claim_uc=r.random() < 0.85, would_claim_uc_childcare=r.random() < 0.92)
    return people, b


def monday(y):
    import datetime
    return 1 + (-datetime.date(y, 9, 1).weekday()) % 7


def clean(people, y, rule):
    """the same family with only the charges the law counts, by hand rules"""
    def ok(f, kind):
        if kind in ("foster", "kinLA") or f["age"] > 17:
            return False
        dob = f.get("date_of_birth")
        if rule == "uc":
            if f["age"] < 16:
                return True
            yy, md = divmod(dob, 10000)
            return yy + 16 + (md >= 901) >= y
        if f["age"] < 15:
            return True
        n = 16 if f.get("is_disabled_for_benefits") else 15
        yy, md = divmod(dob, 10000)
        # first Monday in September after that birthday, in this tax year or later
        e = yy + n if md < 900 + monday(yy + n) else yy + n + 1
        return e >= y
    some = any(k != "adult" and ok(f, k) for f, k in people)
    out = []
    for f, k in people:
        keep = some if k == "adult" else ok(f, k)
        g = dict(f)
        if not keep and g.get("childcare_expenses", 0):
            g["childcare_expenses"] = 0
        out.append((g, k))
    return out


def homes(seed, y, n, dep):
    r = random.Random(3505_000 + seed)
    res = []
    for h in range(n):
        fams = [family(r, y) for _ in range(2 if r.random() < 0.2 else 1)]
        hh = dict(region=REG[h % len(REG)], council_tax=r.choice([1200, 1800, 3500]), rent=r.choice([0, 0, 6000, 12000]), tenure_type="RENT_PRIVATELY",
                  savings=r.choice([0, 0, 0, 0, 0, 0, 7000, 20000]))
        if dep:
            for people, _ in fams:
                for f, k in people:
                    f[DEP] = k in ("own", "kin", "adopt", "grown")
        res.append((fams, hh))
    return res


def simulate(res, y, reform):
    P, B, H = {}, {}, {}
    for h, (fams, hh) in enumerate(res):
        for t in range(3):
            mem = []
            for b, (people, bf) in enumerate(fams):
                pp = people if t == 0 else clean(people, y, "uc" if t == 1 else "ctr")
                names = [f"p{h}_{t}_{b}_{j}" for j in range(len(pp))]
                for m, (f, k) in zip(names, pp):
                    P[m] = {q: {y: v} for q, v in f.items()}
                B[f"b{h}_{t}_{b}"] = {"members": names, **{q: {y: v} for q, v in bf.items()}}
                mem += names
            H[f"h{h}_{t}"] = {"members": mem, **{q: {y: v} for q, v in hh.items()}}
    s = Simulation(situation={"people": P, "benunits": B, "households": H}, **({"reform": reform} if reform else {}))
    cols = []
    ps = s.populations
    for v in OUT:
        x = np.asarray(s.calculate(v, y), float)
        e = s.tax_benefit_system.get_variable(v).entity.key
        if e != "household":
            pid = ps["household"].members_entity_id
            if e == "benunit":
                bid = ps["benunit"].members_entity_id
                first = {}
                for i, bb in enumerate(bid):
                    first.setdefault(int(bb), int(pid[i]))
                pid = np.array([first[i] for i in range(len(x))])
            x = np.bincount(pid, weights=x, minlength=len(H))
        cols.append(np.round(x, 2).reshape(-1, 3))
    return np.stack(cols, 2)


span = "2016-01-01.2100-12-31"
TAPER = {"gov.dwp.universal_credit.means_test.reduction_rate": {span: 0.5}}
CAP = {"gov.dwp.universal_credit.elements.childcare.coverage_rate": {span: 0.7}, "gov.dwp.universal_credit.elements.childcare.cap.1": {span: 300}}
RUNS = [
    [(2016, 0, None), (2018, 0, None)], [(2020, 0, None), (2022, 0, None)], [(2023, 0, None), (2024, 0, None)], [(2025, 0, None), (2026, 0, None)],
    [(2027, 0, None), (2030, 0, None)], [(2026, 1, None), (2025, 1, TAPER)],
]
N = 80


@pytest.mark.parametrize("k", range(len(RUNS)))
def test_draw(k):
    data = []
    for i, (y, dep, ref) in enumerate(RUNS[k]):
        v = simulate(homes(5000 + 100 * k + i, y, N, dep), y, ref)
        data.append([y, dep, bool(ref), v.tolist()])
    s = base64.b64encode(zlib.compress(json.dumps(data).encode(), 9)).decode()
    pytest.fail("T\n" + "\n".join(f"ZZ{k}|{j // 16000}|{s[j:j + 16000]}" for j in range(0, len(s), 16000)), pytrace=False)
