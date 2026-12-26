import random
import pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system

HAS = "ni_pip_supplementary_payment" in system.variables
NEW = ["pre_transfer_dla_weekly", "pip_at_reassessment_weekly", "ni_pip_supplementary_payment_weeks"]
CAP = {2015: 0, 2016: 38, 2017: 53, 2018: 53, 2019: 52, 2020: 0, 2021: 10, 2027: 52, 2028: 0, 2029: 0}
DLA = [21.8, 22.6, 55.1, 72.65, 77.45, 82.3, 92.29, 92.3, 92.31, 108.55, 139.75, 148.4, 184.3, 184.45]
PIP = [0, 28.7, 29.2, 72.65, 73.9, 82.3, 101.75, 108.55, 110.4, 137.25]
OUT = ["household_net_income", "hbai_household_net_income", "household_benefits", "gov_spending", "universal_credit",
       "housing_benefit", "pension_credit", "council_tax_benefit", "income_tax", "pip", "income_support", "northern_ireland_benefit_cap_payment"]


def cap(y):
    return CAP.get(y, 53)


def draw(year, n, new):
    r = random.Random(3607 * 100 + year)
    P, B, H, exp = {}, {}, {}, []
    yrs = [year - 3, year - 2, year - 1, year]
    for h in range(n):
        mem = []
        reg = r.choice(["NORTHERN_IRELAND"] * 3 + ["LONDON", "SCOTLAND", "WALES"])
        for f in range(r.choice([1, 1, 2])):
            names = []
            for a in range(r.choice([1, 2, 2, 3])):
                nm = f"p{h}_{f}_{a}"
                age = r.choice([17, 30, 52, 70]) if a < 2 else r.choice([4, 12, 17])
                q = {"age": {y: age for y in yrs}, "employment_income": {y: r.choice([0, 0, 9000, 31000]) for y in yrs},
                     "private_pension_income": {year: r.choice([0, 0, 5200])}, "pip": {year: r.choice([0, 1500, 4279.6])}}
                dla = pip = None
                wk = {}
                if r.random() < .55 and age >= 16:
                    t = r.choice(yrs)
                    dla, pip = r.choice(DLA), r.choice(PIP)
                    q[NEW[0]] = {t: dla}
                    q[NEW[1]] = {t: pip}
                    if t < year and r.random() < .3:
                        q[NEW[0]][t + 1] = dla = r.choice(DLA)
                    if t < year and r.random() < .3:
                        q[NEW[1]][t + 1] = pip = r.choice(PIP)
                    wk = {t: r.choice([0, 1, 10, 26, 40, 52, 53, 54, -2])}
                    if t < year:
                        wk[t + 1] = r.choice([0, 13, 26, 30, 52])
                    if t < year - 1 and r.random() < .3:
                        wk[t + 2] = 5
                    q[NEW[2]] = dict(wk)
                if not new:
                    for k in NEW:
                        q.pop(k, None)
                P[nm] = q
                names.append(nm)
                c = lambda y: min(max(wk.get(y, 0), 0), cap(y)) if y >= 2015 else 0
                w = min(c(year), 53 - c(year - 1))
                if c(year - 2) or c(year - 3):
                    w = 0
                loss = round((dla or 0) * 100) - round((pip or 0) * 100)
                e = (loss * 3 // 4) * w / 100 if dla and pip and loss >= 1000 and reg == "NORTHERN_IRELAND" and year >= 2016 else 0
                exp.append(e)
            B[f"f{h}_{f}"] = {"members": names, "would_claim_uc": {year: r.random() < .7}}
            mem += names
        H[f"h{h}"] = {"members": mem, "region": {y: reg for y in yrs}, "rent": {year: r.choice([0, 6000])}, "tenure_type": {year: "RENT_PRIVATELY"}}
    return {"people": P, "benunits": B, "households": H}, exp


def test_draw():
    if not HAS:
        pytest.fail("no variables on main")
    lines, tot = [], [0, 0, 0, 0.0, 0.0]
    for year in range(2018, 2030):
        s, exp = draw(year, 60, True)
        base, _ = draw(year, 60, False)
        try:
            a, b = Simulation(situation=s), Simulation(situation=base)
            pay = a.calculate("ni_pip_supplementary_payment", year)
            bad = [(n, round(float(x), 2), e) for n, x, e in zip(s["people"], pay, exp) if abs(x - e) > .01]
            per = {}
            for h, v in s["households"].items():
                per[h] = 0
            for n, x in zip(s["people"], pay):
                per["h" + n[1:].split("_")[0]] += float(x)
            line = f"{year}: paid {sum(x > 0 for x in pay)} of {len(pay)}, max {max(pay):.2f}, wrong {len(bad)} {bad[:3]}"
            for v in OUT:
                d = a.calculate(v, year) - b.calculate(v, year)
                want = list(per.values()) if v in OUT[:4] else [0] * len(d)
                m = max(abs(float(x) - w) for x, w in zip(d, want))
                if m > .02:
                    line += f" {v}:{m:.2f}"
            lines.append(line)
        except Exception as e:
            lines.append(f"{year} ERR {e!r}"[:380])
    print("\n".join(l[:390] for l in lines))
    pytest.fail("table")


def one(people, year, reform=None, regs=None):
    s = Simulation(situation={"people": people, "benunits": {k: {"members": [k]} for k in people},
                              "households": {k: {"members": [k], "region": (regs or {}).get(k, {y: "NORTHERN_IRELAND" for y in range(2014, year + 1)})} for k in people}}, reform=reform)
    return [round(float(x), 2) for x in s.calculate("ni_pip_supplementary_payment", year)]


def test_probe():
    A = lambda d, p, w, **k: {"age": {2025: 40}, NEW[0]: d, NEW[1]: p, NEW[2]: w, **k}
    L = []
    def add(n, *a, **k):
        try:
            L.append(f"{n}: {one(*a, **k)}")
        except Exception as e:
            L.append(f"{n}: ERR {e!r}"[:380])
    x = A({2024: 184.3}, {2024: 28.7}, {2024: 1, 2025: 52})
    add("review pair alone", {"a": x}, 2025)
    add("review pair with other", {"a": x, "b": A({2025: 100}, {2025: 73.9}, {2025: 1})}, 2025)
    add("scalar entry", {"a": {"age": 40, NEW[0]: 139.75, NEW[1]: 82.3, NEW[2]: 52}}, 2025)
    add("region only entered in 2024", {"a": x}, 2025, regs={"a": {2024: "NORTHERN_IRELAND"}})
    add("moved to England in 2025", {"a": x}, 2025, regs={"a": {2024: "NORTHERN_IRELAND", 2025: "LONDON"}})
    add("moved to NI in 2025", {"a": x}, 2025, regs={"a": {2024: "LONDON", 2025: "NORTHERN_IRELAND"}})
    add("later award correction to nil", {"a": A({2024: 139.75}, {2024: 82.3, 2025: 0}, {2024: 10, 2025: 30})}, 2025)
    add("awards entered in the later year only", {"a": A({2025: 139.75}, {2025: 82.3}, {2024: 10, 2025: 42})}, 2024)
    for rate in (0.7, 0.9, 1, 0.35):
        add(f"rate {rate}, loss 10.00/57.45/11.10", {"a": A({2025: 92.3}, {2025: 82.3}, {2025: 1}), "b": A({2025: 139.75}, {2025: 82.3}, {2025: 1}), "c": A({2025: 93.4}, {2025: 82.3}, {2025: 1})}, 2025, reform={"gov.dfc.pip_supplementary_payment.rate": {"2025": rate}})
    add("minimum loss reform 20", {"b": A({2025: 100}, {2025: 82.3}, {2025: 1})}, 2025, reform={"gov.dfc.pip_supplementary_payment.minimum_loss": {"2025": 20}})
    add("negatives", {"a": A({2025: -5}, {2025: 82.3}, {2025: 9}), "b": A({2025: 100}, {2025: -5}, {2025: 9}), "c": A({2025: 100}, {2025: 30}, {2025: -9})}, 2025)
    print("\n".join(L))
    pytest.fail("table")
