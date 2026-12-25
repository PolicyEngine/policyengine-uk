"""Throwaway: print amounts for drawn made-up households."""
import base64, random, zlib
from fractions import Fraction as F
import pytest

LIMIT = {2015: 110, 2016: 110, 2017: 116, 2018: 120, 2019: 123, 2020: 128, 2021: 128, 2022: 132, 2023: 139, 2024: 151, 2025: 196, 2026: 204, 2027: 204, 2030: 204, 2031: 204}
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
OUT = ["carers_allowance_weekly_earnings_above_limit", "carers_allowance", "carer_support_payment", "carers_allowance_earnings", "income_tax", "universal_credit", "pension_credit", "household_net_income"]


def households(year, n=140):
    rng = random.Random(year)
    out = []
    top = LIMIT[year] * 52
    for i in range(n):
        kind = ["trader", "employee", "mixed", "couple", "two", "odd", "exact"][i % 7]
        h = dict(kind=kind, region=rng.choice(REGIONS), people=[], uc=rng.random() < 0.5)
        near = lambda: round(top * rng.uniform(0.99, 1.008), 2)
        if kind == "trader":
            h["people"] = [dict(age=rng.choice([20, 45, 64, 66, 70]), se=near(), pp=rng.choice([0, 0, 500]))]
            h["people"][0]["se"] += h["people"][0]["pp"] / 2
        elif kind == "employee":
            pay = rng.uniform(9000, 16000); pen = max(0, 2 * (min(pay, 1e9) - max(0, pay - 12570) * .32 - near()))
            h["people"] = [dict(age=rng.choice([16, 45, 66]), pay=round(pay, 2), ep=round(pen * .4, 2), pp=round(pen * .6, 2))]
        elif kind == "mixed":
            t = near(); s = rng.random()
            h["people"] = [dict(age=45, pay=round(t * s, 2), se=round(t * (1 - s), 2))]
        elif kind == "couple":
            h["people"] = [dict(age=rng.choice([45, 71]), se=near(), sp=rng.choice([0, 3000, 10000])), dict(age=rng.choice([44, 68]), se=rng.choice([0, near()]), pay=rng.choice([0, 9000]))]
            h["same"] = rng.random() < 0.7
        elif kind == "two":
            h["people"] = [dict(age=50, se=near()), dict(age=24, se=near())]
        elif kind == "odd":
            h["people"] = [dict(age=45, se=rng.choice([-3000, 0, 20000, 14000, 60000]), pay=rng.choice([0, near(), 30000, -100]), ep=rng.choice([0, 400]), pp=rng.choice([0, 7000]))]
        else:
            days = 366 if (year + 1) % 4 == 0 else 365
            p = F(LIMIT[year] * 100 + 1, 100) * days / 7
            pence = -int(-(p * 100) // 1)
            h["people"] = [dict(age=45, se=(pence + rng.choice([-1, 0, 1])) / 100)]
        out.append(h)
    return out


def situation(year, hh):
    P, B, H = {}, {}, {}
    key = dict(age="age", se="self_employment_income", pay="employment_income", ep="employee_pension_contributions", pp="personal_pension_contributions", sp="state_pension_reported")
    for i, h in enumerate(hh):
        names = []
        for j, q in enumerate(h["people"]):
            P[f"p{i}_{j}"] = {**{key[k]: {year: v} for k, v in q.items()}, "care_hours": {year: 40}}
            names.append(f"p{i}_{j}")
        fams = [[x] for x in names] if h["kind"] == "two" else [names]
        for j, f in enumerate(fams):
            B[f"b{i}_{j}"] = {"members": f, "would_claim_uc": {year: h["uc"]}}
            if "same" in h:
                B[f"b{i}_{j}"]["partners_care_for_same_severely_disabled_person"] = {year: h["same"]}
        H[f"h{i}"] = {"members": names, "region": {year: h["region"]}}
    return {"people": P, "benunits": B, "households": H}


def run(year, hh, reform=None):
    from policyengine_uk import Simulation
    sim = Simulation(situation=situation(year, hh), reform=reform)
    return {v: [round(float(x) * 100) for x in sim.calculate(v, year)] for v in OUT}


@pytest.mark.parametrize("years", [[2015, 2016, 2017, 2018], [2019, 2020, 2021, 2022], [2023, 2024, 2025], [2026, 2027, 2030, 2031]])
def test_table(years):
    out = {y: run(y, households(y)) for y in years}
    pytest.fail("ZZ" + base64.b64encode(zlib.compress(repr(out).encode(), 9)).decode())


def test_reforms():
    """Weekly excess (pence) beside the annual figure, employees only: they should agree."""
    from policyengine_core.reforms import Reform
    from policyengine_uk import Simulation

    def neut(name):
        class R(Reform):
            def apply(self):
                self.neutralize_variable(name)
        return R
    n = "gov.hmrc.national_insurance.class_1.employee_scale"
    reforms = dict(
        none=None,
        year_rate={n + "[1].rate": {"2025": 0.2}},
        mid_rate={n + "[1].rate": {"2025-10-01.2026-12-31": 0.2}},
        fiscal_rate={n + "[1].rate": {"2025-04-06.2026-04-05": 0.2}},
        mid_threshold={n + "[1].threshold": {"2025-10-01.2026-12-31": 100}},
        neut_total=neut("ni_class_1_employee"),
        neut_primary=neut("ni_class_1_employee_primary"),
        neut_income=neut("ni_class_1_income"),
        neut_liable=neut("ni_class_1_primary_liable"),
        limit={"gov.dwp.carers_allowance.earnings_limit": {"2025": 150}},
    )
    lines = []
    people = [dict(age=45, pay=20000, ep=4000), dict(age=45, pay=16000), dict(age=45, pay=60000, ep=2000), dict(age=66, pay=20000)]
    hh = [dict(kind="x", region="LONDON", people=[q], uc=False) for q in people]
    for name, r in reforms.items():
        try:
            sim = Simulation(situation=situation(2025, hh), reform=r)
            ex = sim.calculate("carers_allowance_weekly_earnings_above_limit", 2025)
            an = sim.calculate("carers_allowance_earnings", 2025)
            ni = sim.calculate("ni_class_1_employee", 2025)
            lim = 150 if name == "limit" else 196
            lines.append(f"{name}: excess {[round(float(x),2) for x in ex]} annual/52-limit {[round(max(0,float(x)/52-lim),2) for x in an]} ni {[round(float(x),2) for x in ni]}")
        except Exception as e:
            lines.append(f"{name}: {type(e).__name__} {str(e)[:150]}")
    pytest.fail("\n".join(["REF " + l for l in lines]))
