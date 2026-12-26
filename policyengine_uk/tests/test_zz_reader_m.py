"""Throwaway comparison of made-up people. Not for merging."""

from random import Random

CAP = True

NI = "gov.hmrc.national_insurance"
PT, UEL = f"{NI}.class_1.employee_scale[1].threshold", f"{NI}.class_1.employee_scale[2].threshold"
LPL, UPL = f"{NI}.class_4.contribution_scale[1].threshold", f"{NI}.class_4.contribution_scale[2].threshold"
R1, R2 = f"{NI}.class_1.employee_scale[1].rate", f"{NI}.class_1.employee_scale[2].rate"
C1, C2 = f"{NI}.class_4.contribution_scale[1].rate", f"{NI}.class_4.contribution_scale[2].rate"
SETS = {
    "none": {},
    "both upper nil": {UEL: 0, UPL: 0},
    "equal": {PT: 300, UEL: 300, LPL: 15000, UPL: 15000},
    "crossed": {PT: 500, UEL: 200, LPL: 20000, UPL: 10000},
    "UEL nil": {UEL: 0},
    "UPL nil": {UPL: 0},
    "normal": {PT: 200, UEL: 600, LPL: 9000, UPL: 30000},
    "all nil": {PT: 0, UEL: 0, LPL: 0, UPL: 0},
    "rates": {UEL: 0, UPL: 0, R1: 0.03, R2: 0.12, C1: 0.02, C2: 0.09},
    "just crossed": {UEL: 150, UPL: 7900},
}
MONTHLY = {2015: 672, 2016: 672, 2017: 680, 2018: 702, 2019: 719, 2020: 792, 2021: 797, 2022: 823}
YS = list(range(2015, 2031))


def ni_people():
    r = Random(3667)
    edge = [0, 1, 672 * 12, 672 * 12 + 12, 8060, 9500, 9876, 9888, 11908, 11909, 12570, 12576, 12588, 15000, 15600, 15612, 10400, 26000, 26012, 50270, 50271, 60000]
    out = []
    for i in range(220):
        pay = r.choice(edge) if r.random() < 0.5 else r.randint(0, 120000)
        profit = r.choice([-4000, 0, 0, 0] + edge) if r.random() < 0.5 else r.randint(0, 120000)
        out.append((pay, profit))
    return out


def reg_100(low, high, main, add, c2_week, c2_paid, c1_main, profit, main_c4):
    """Regulation 100(3), step by step."""
    lpl, upl = min(low, high), max(low, high)
    two = (upl - lpl) * main
    three = two + 53 * c2_week
    four = three - c2_paid - c1_main
    if abs(four) < 0.005:
        four = 0
    if four > 0 and four > c1_main + c2_paid + main_c4 + 0.0005:
        return four
    four = max(four, 0)
    five = four / main if main else float("inf")
    six = min(upl, profit) - lpl
    seven = max(0, six - five)
    return four + seven * add + max(0, profit - upl) * add


def test_oracle():
    import numpy as np
    import pytest

    from policyengine_uk import Simulation

    people = ni_people()
    lines = []
    for label, changes in SETS.items():
        reform = {k: {"2015-01-01.2030-12-31": v} for k, v in changes.items()}
        names = [f"p{i}" for i in range(len(people))]
        g = {n: {"members": [n]} for n in names}
        s = {
            "people": {
                n: {"age": {y: 40 for y in YS}, "employment_income": {y: a for y in YS}, "self_employment_income": {y: b for y in YS}}
                for n, (a, b) in zip(names, people)
            },
            "benunits": g,
            "households": g,
        }
        sim = Simulation(situation=s, **({"reform": reform} if reform else {}))
        pars = sim.tax_benefit_system.parameters
        bad1 = bad4 = neg = badm = 0
        y1, y4 = {}, {}
        w1 = w4 = wm = (0, None)
        for y in YS:
            e = np.zeros(len(people))
            c1m = np.zeros(len(people))
            pay = np.array(sim.calculate("ni_class_1_income", y), float)
            prof = np.maximum(np.array([p[1] for p in people], float), 0)
            for m in range(1, 13):
                p = pars(f"{y}-{m:02d}-01").gov.hmrc.national_insurance.class_1.employee_scale
                late = pars(f"{y + (m < 4)}-{m:02d}-28").gov.hmrc.national_insurance.class_1.employee_scale
                pt, uel = p.components[1].threshold * 52 / 12, p.components[2].threshold * 52 / 12
                gate = pt
                if PT not in changes:
                    gate = MONTHLY.get(y, 1048)
                    if y == 2022 and m not in (4, 5, 6):
                        gate = 1048
                x = pay / 12
                main = p.components[1].rate * np.maximum(0, np.minimum(x, uel) - pt)
                c1m += main
                e += main + late.components[2].rate * np.maximum(0, x - uel) * (x > gate)
            got = np.array(sim.calculate("ni_class_1_employee", y), float)
            d = np.abs(got - e)
            bad1 += int((d > 0.03).sum())
            y1[y] = int((d > 0.03).sum())
            k = int(d.argmax())
            if d[k] > w1[0]:
                w1 = (round(float(d[k]), 2), (y, people[k], round(float(got[k]), 2), round(float(e[k]), 2)))
            neg += int((got < 0).sum())
            q = pars(f"{y}-06-01").gov.hmrc.national_insurance
            sc = q.class_4.contribution_scale.components
            lo, hi, r1, r2 = sc[1].threshold, sc[2].threshold, sc[1].rate, sc[2].rate
            c2 = np.array(sim.calculate("ni_class_2", y), float) if y < 2024 else np.zeros(len(people))
            week = q.class_2.flat_rate if y < 2024 else 0
            m4 = r1 * np.maximum(0, np.minimum(prof, hi) - lo)
            full = m4 + r2 * np.maximum(0, prof - hi)
            want = np.array([
                min(f, reg_100(lo, hi, r1, r2, week, b, a, z, mm)) if (t > 0 or b > 0) and f > 0 else f
                for f, a, b, z, mm, t in zip(full, c1m, c2, prof, m4, np.array(sim.calculate("ni_class_1_employee", y), float))
            ])
            got4 = np.array(sim.calculate("ni_class_4", y), float)
            d = np.abs(got4 - want)
            bad4 += int((d > 0.03).sum())
            y4[y] = int((d > 0.03).sum())
            k = int(d.argmax())
            if d[k] > w4[0]:
                w4 = (round(float(d[k]), 2), (y, people[k], round(float(got4[k]), 2), round(float(want[k]), 2)))
            d = np.abs(np.array(sim.calculate("ni_class_4_main", y), float) - m4)
            badm += int((d > 0.03).sum())
        lines.append(f"{label}: of {len(people) * 16}: employee wrong {bad1} {w1}; class4 wrong {bad4} {w4}; c4main wrong {badm}; negative {neg}; years {[(k, v) for k, v in y1.items() if v]} {[(k, v) for k, v in y4.items() if v]}")
    pytest.fail("\n".join(["ORACLE"] + lines), pytrace=False)


def test_directors_and_ages():
    """A 2022-23 director, and people who reach State Pension age or 16 in the year."""
    import pytest

    from policyengine_uk import Simulation

    lines = []
    people = [
        {"is_full_year_category_a_director": True, "age": 40},
        {"age": 65}, {"age": 66}, {"age": 66, "months_since_last_birthday": 4}, {"age": 15}, {"age": 16},
    ]
    for label in ("none", "both upper nil", "crossed", "just crossed"):
        for y in (2015, 2022, 2026):
            names = [f"p{i}_{a}" for a in (12000, 30000, 80000) for i in range(len(people))]
            rows = [dict(p, employment_income=a, self_employment_income=20000) for a in (12000, 30000, 80000) for p in people]
            g = {n: {"members": [n]} for n in names}
            reform = {k: {"2015-01-01.2030-12-31": v} for k, v in SETS[label].items()}
            try:
                sim = Simulation(situation={"people": {n: {k: {y: v} for k, v in r.items()} for n, r in zip(names, rows)}, "benunits": g, "households": g}, **({"reform": reform} if reform else {}))
                for v in ("ni_class_1_employee", "ni_class_4"):
                    lines.append(f"{label} {y} {v}: {[round(float(x), 2) for x in sim.calculate(v, y)]}")
            except Exception as error:
                lines.append(f"{label} {y}: {type(error).__name__} {str(error)[:120]}")
    pytest.fail("\n".join(["AGES"] + lines), pytrace=False)
