"""Throwaway: print amounts for drawn made-up households."""
import base64, random, zlib
from fractions import Fraction as F
import pytest

LIMIT = {2015: 110, 2016: 110, 2017: 116, 2018: 120, 2019: 123, 2020: 128, 2021: 128, 2022: 132, 2023: 139, 2024: 151, 2025: 196, 2026: 204, 2027: 204, 2030: 204, 2031: 204}
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
OUT = ["carers_allowance_weekly_earnings_above_limit", "carers_allowance", "carer_support_payment", "scottish_carer_supplement", "carers_allowance_pre_overlap", "carer_support_payment_pre_overlap", "is_entitled_to_carer_benefit", "income_tax", "universal_credit", "pension_credit", "household_net_income"]


RATE = {2015: 62.10, 2016: 62.10, 2017: 62.70, 2018: 64.60, 2019: 66.15, 2020: 67.25, 2021: 67.60, 2022: 69.70, 2023: 76.75, 2024: 81.90, 2025: 83.30, 2026: 86.45, 2027: 86.45, 2030: 86.45, 2031: 86.45}
WEEKS = False


def households(year, n=160, supplied=False):
    rng = random.Random(2000 + year)
    out = []
    full = round(RATE[year] * 52, 2)
    for i in range(n):
        kind = ["single", "single", "couple", "two", "taper", "notcarer", "pension_age", "supplied"][i % 8]
        kind = "supplied" if supplied else "single" if kind == "supplied" else kind
        h = dict(kind=kind, region=rng.choice(REGIONS), people=[], uc=rng.random() < 0.5, hc=rng.choice([0, 6000]))

        def carer(**k):
            q = dict(age=rng.choice([24, 45, 60]), hours=40)
            w = rng.choice([None, None, 0, 1, 24, 51.5, 52, 60, -3])
            q["wwp"] = rng.choice([0, -1000, 1000, 3000, full, full - 0.01, full + 0.01, 9783.80, rng.randrange(1, 900000) / 100])
            if w is not None and WEEKS:
                q["weeks"] = w
            q["ib"] = rng.choice([0, 0, 0, -500, 520, 3000, full])
            q.update(k)
            return q
        if kind == "single":
            h["people"] = [carer()]
        elif kind == "couple":
            h["people"] = [carer(), carer()]
            h["same"] = rng.random() < 0.6
        elif kind == "two":
            h["people"] = [carer(), dict(age=24, hours=0, wwp=2000)]
        elif kind == "taper":
            h["people"] = [carer(pay=rng.choice([11000, 11500, 13000, 20000]))]
        elif kind == "notcarer":
            h["people"] = [carer(hours=0)]
        elif kind == "pension_age":
            h["people"] = [carer(age=78, sp=rng.choice([0, 3000, 9000]), priv=rng.choice([0, 20000]))]
        else:
            h["people"] = [carer(hours=0, pre=round(rng.choice([13, 26, 51]) * RATE[year], 2), pre_name="carer_support_payment_pre_overlap" if h["region"] == "SCOTLAND" and year >= 2025 else "carers_allowance_pre_overlap")]
        out.append(h)
    return out


def situation(year, hh):
    P, B, H = {}, {}, {}
    key = dict(age="age", se="self_employment_income", pay="employment_income", ep="employee_pension_contributions", pp="personal_pension_contributions", sp="state_pension_reported", hours="care_hours", wwp="war_widows_pension", weeks="war_widows_pension_weeks", ib="incapacity_benefit", priv="private_pension_income")
    for i, h in enumerate(hh):
        names = []
        for j, q in enumerate(h["people"]):
            P[f"p{i}_{j}"] = {(q["pre_name"] if k == "pre" else key[k]): {year: v} for k, v in q.items() if k != "pre_name"}
            names.append(f"p{i}_{j}")
        fams = [[x] for x in names] if h["kind"] == "two" else [names]
        for j, f in enumerate(fams):
            B[f"b{i}_{j}"] = {"members": f, "would_claim_uc": {year: h["uc"]}, "uc_housing_costs_element": {year: h["hc"]}}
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
    out |= {y + 1000: run(y, households(y, 60, True)) for y in years if y < 2027}
    pytest.fail("ZZ" + base64.b64encode(zlib.compress(repr(out).encode(), 9)).decode())


def test_reforms():
    from policyengine_uk import Simulation

    people = [dict(age=45, hours=40, wwp=3000), dict(age=45, hours=40, wwp=2400, ib=500), dict(age=45, hours=40, wwp=3000, pay=13000), dict(age=45, hours=40, ib=1000)]
    reforms = dict(
        none=None,
        rate={"gov.dwp.carers_allowance.rate": {"2026": 100}},
        csp_rate={"gov.social_security_scotland.carer_support_payment.rate": {"2026": 100}},
        taper={"gov.dwp.carers_allowance.earnings_taper.applies": {"2026": 1}},
        empty={"gov.dwp.carers_allowance.overlapping_benefits": {"2026": []}, "gov.social_security_scotland.carer_support_payment.overlapping_benefits": {"2026": []}},
        only_ib={"gov.dwp.carers_allowance.overlapping_benefits": {"2026": ["incapacity_benefit"]}},
        zero_rate={"gov.dwp.carers_allowance.rate": {"2026": 0}},
    )
    lines = []
    for region in ("LONDON", "SCOTLAND", "NORTHERN_IRELAND"):
        hh = [dict(kind="x", region=region, people=[q], uc=False, hc=0) for q in people]
        for name, r in reforms.items():
            try:
                sim = Simulation(situation=situation(2026, hh), reform=r)
                f = lambda v: [round(float(x), 2) for x in sim.calculate(v, 2026)]
                lines.append(f"{region[:3]} {name}: CA {f('carers_allowance')} CSP {f('carer_support_payment')} SCS {f('scottish_carer_supplement')}")
            except Exception as e:
                lines.append(f"{region[:3]} {name}: {type(e).__name__} {str(e)[:150]}")
    pytest.fail("\n".join(["REF " + l for l in lines]))
