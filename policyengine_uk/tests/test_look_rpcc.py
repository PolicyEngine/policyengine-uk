import hashlib

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    APPROPRIATE_PERCENTAGE as AP,
)

PAY = "employment_income_before_lsr"
CHANGE = "employer_ni_fixed_employer_cost_change"
SPAN = "2015-01-01.2100-12-31"
C1 = "gov.hmrc.national_insurance.class_1."
EN = "gov.contrib.policyengine.employer_ni."
SSP = "pension_contributions_via_salary_sacrifice"


def r(**k):
    return {name: {SPAN: value} for name, value in k.items()}


REFORMS = {
    "none": None,
    "taper": {"gov.dwp.universal_credit.means_test.reduction_rate": {SPAN: 0.4}},
    "rate": {C1 + "employer_scale[1].rate": {SPAN: 0.17}},
    "ST": {C1 + "employer_scale[1].threshold": {SPAN: 130}},
    "UST": {C1 + "thresholds.upper_secondary_threshold": {SPAN: 400}},
    "AUST": {C1 + "thresholds.apprentice_upper_secondary_threshold": {SPAN: 300}},
    "ages": {
        C1 + "secondary_zero_rate_age_limits.under_21_group": {SPAN: 23},
        C1 + "secondary_zero_rate_age_limits.relevant_apprentice": {SPAN: 22},
    },
    "pension": {EN + "exempt_employer_pension_contributions": {SPAN: False}},
    "car": {AP + ".zero_emission": {SPAN: 0.5}},
    "fuel+cap": {
        "gov.hmrc.income_tax.benefits_in_kind.car_fuel.multiplier": {SPAN: 40_000},
        "gov.hmrc.income_tax.benefits_in_kind.company_car.capital_contribution_cap": {
            SPAN: 0
        },
    },
    "sscap": {"gov.hmrc.national_insurance.salary_sacrifice_pension_cap": {SPAN: 1_000}},
    "all": {
        AP + ".zero_emission": {SPAN: 0.0},
        C1 + "employer_scale[1].rate": {SPAN: 0.10},
        C1 + "employer_scale[1].threshold": {SPAN: 60},
        EN + "exempt_employer_pension_contributions": {SPAN: False},
    },
}
REGIONS = ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST"]
EXACT = [0, 1, 4_992, 5_000, 5_008.01, 8_112, 9_100, 12_570, 50_000, 50_270, 50_350.57]


def draw(year, n=26):
    g = np.random.default_rng(year)
    homes = []
    for _ in range(n):
        people = []
        for _ in range(int(g.integers(1, 4))):
            p = {
                "age": int(g.choice([8, 15, 16, 17, 20, 21, 22, 24, 25, 40, 58, 68])),
                PAY: float(
                    g.choice(EXACT) if g.random() < 0.35 else round(g.uniform(0, 130_000), 2)
                ),
            }
            if p["age"] < 15:
                p[PAY] = 0.0
            if g.random() < 0.3:
                p["is_apprentice"] = True
            if g.random() < 0.5:
                p["company_car_list_price"] = float(g.integers(5, 90) * 1_000)
                p["company_car_fuel_type"] = str(g.choice(["ELECTRIC", "PETROL"]))
                p["company_car_co2_emissions"] = (
                    0.0 if p["company_car_fuel_type"] == "ELECTRIC" else 120.0
                )
                p["company_car_private_fuel_provided"] = bool(g.random() < 0.5)
                p["company_car_capital_contributions"] = float(g.choice([0, 3_000]))
            if g.random() < 0.3:
                p["employer_pension_contributions"] = float(g.integers(0, 9_000))
            if g.random() < 0.2:
                p["statutory_maternity_pay"] = float(g.integers(0, 6_000))
            if g.random() < 0.2:
                p[SSP] = float(g.integers(0, 6_000))
            people.append(p)
        people[0]["age"] = max(people[0]["age"], 20)
        homes.append((str(g.choice(REGIONS)), people))
    return homes


def situation(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, (region, people) in enumerate(homes):
        names = [f"h{h}p{i}" for i in range(len(people))]
        for name, p in zip(names, people):
            s["people"][name] = {k: {year: v} for k, v in p.items()}
        s["benunits"][f"b{h}"] = {"members": names}
        s["households"][f"h{h}"] = {"members": names, "region": {year: region}}
    return s


def v(sim, name, year):
    return np.asarray(sim.calculate(name, year), dtype=float)


def cost_at(sim, pay, year, apprentice, bik):
    """An employer's cost worked out from SSCBA 1992 ss. 6, 9, 9A, 9B, 10."""
    p = sim.tax_benefit_system.parameters(f"{year}-01-01" if False else str(year))
    ni = p.gov.hmrc.national_insurance
    c1 = ni.class_1
    rate = float(c1.employer_scale.components[1].rate)
    age = v(sim, "age", year)
    t = np.full(len(age), float(c1.employer_scale.components[1].threshold))
    lim = c1.secondary_zero_rate_age_limits
    u = age < lim.under_21_group
    t[u] = np.maximum(t[u], c1.thresholds.upper_secondary_threshold)
    a = apprentice & (age < lim.relevant_apprentice)
    t[a] = np.maximum(t[a], c1.thresholds.apprentice_upper_secondary_threshold)
    sp = sum(
        v(sim, f"statutory_{k}_pay", year) for k in ("sick", "maternity", "paternity")
    )
    pen = v(sim, "employer_pension_contributions", year)
    exempt = p.gov.contrib.policyengine.employer_ni.exempt_employer_pension_contributions
    earn = pay + sp + v(sim, "salary_sacrifice_pension_ni_excess", year)
    if not exempt:
        earn = earn + pen
    one_a = 0.1453 if year == 2022 else rate
    c1s = np.where(age >= 16, rate * np.maximum(earn - t * 52, 0), 0)
    return pay + sp + pen + c1s + one_a * bik, c1s, one_a * bik


@pytest.mark.parametrize("year", [2015, 2016, 2019, 2020, 2022, 2025, 2026, 2030])
def test_drawn(year):
    homes = draw(year)
    apprentice = np.array([p.get("is_apprentice", False) for _, ps in homes for p in ps])
    own_home = np.array([h for h, (_, ps) in enumerate(homes) for _ in ps])
    base = Simulation(situation=situation(homes, year))
    bik0 = v(base, "benefits_in_kind", year)
    pay0 = v(base, "employment_income", year)
    c0, c1s0, one0 = cost_at(base, pay0, year, apprentice, bik0)
    model0 = v(base, "ni_employer", year)
    age = v(base, "age", year)
    lines = [
        f"{year}: n={len(age)} cars={(bik0 > 0).sum()} base charge err={np.abs(model0 - c1s0 - one0).max():.3f}"
    ]
    old = (bik0 == 0) & (age >= 16)
    clean_home = np.array(
        [old[own_home == h].all() for h in range(len(homes))]
    )
    for name, reform in REFORMS.items():
        try:
            sim = Simulation(situation=situation(homes, year), reform=reform)
            bik = v(sim, "benefits_in_kind", year)
            pay = v(sim, "employment_income", year)
            change = v(sim, CHANGE, year)
            hh = v(sim, "household_net_income", year)
        except Exception as e:
            lines.append(f"{name}: {type(e).__name__} {str(e)[:80]}")
            continue
        # The pay before the response, under the reform.
        before = pay - change
        cb, cs, oa = cost_at(sim, before, year, apprentice, bik)
        moved = np.abs((cs + oa) - (c1s0 + one0)) > 0.02
        after, _, _ = cost_at(sim, pay, year, apprentice, bik)
        held = np.abs(after - c0)
        # Who should respond: paid, and a charge that differs at the same pay.
        want = moved & (before > 0)
        floor = pay <= 0.005
        ok = np.where(want & ~floor, held < 0.05, np.where(want, True, np.abs(change) < 0.02))
        if name == "sscap":
            ok = np.abs(change) < 0.02
        bad = np.flatnonzero(~ok)
        resid = np.abs(v(sim, "adjusted_employer_cost", year) - after).max()
        rb = np.abs(v(sim, "baseline_employer_cost", year) - c0).max()
        tot = np.abs(v(sim, "employer_cost", year) - after).max()
        h1 = hashlib.md5(pay[old].astype("f4").tobytes()).hexdigest()[:6]
        h2 = hashlib.md5(hh[clean_home].astype("f4").tobytes()).hexdigest()[:6]
        lines.append(
            f"{name}: want={want.sum()} floor={(want & floor).sum()} bad={len(bad)} "
            f"adj={resid:.2f} base={rb:.2f} cost={tot:.2f} sum={change.sum():.2f} {h1} {h2}"
            + (
                f" first bad i={bad[0]} age={age[bad[0]]} pay={before[bad[0]]:.2f}"
                f" chg={change[bad[0]]:.2f} bik={bik0[bad[0]]:.0f} held={held[bad[0]]:.2f}"
                if len(bad)
                else ""
            )
        )
    if year in (2022, 2026):
        reform = REFORMS["all"]
        joint = v(Simulation(situation=situation(homes, year), reform=reform), CHANGE, year)
        gaps = []
        for h in range(10):
            alone = v(
                Simulation(situation=situation([homes[h]], year), reform=reform),
                CHANGE,
                year,
            )
            gaps.append(np.abs(alone - joint[own_home == h]).max())
        lines.append(f"alone against together: {max(gaps):.4f}")
    short = []
    for x in lines[1:]:
        w = x.split()
        short.append(x[:70] if "bad=" not in x or "bad=0 " not in x else f"{w[0]}{w[-2]}/{w[-1]}")
    full = [x for x in lines if "first bad" in x]
    text = lines[0] + "\n" + " ".join(short)
    pytest.fail("\n".join(text[i : i + 380] for i in range(0, 1900, 380)) + "\n" + "\n".join(full)[:900], pytrace=False)
