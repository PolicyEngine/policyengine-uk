"""Throwaway comparison of drawn homes. Not for merging."""

import base64
import struct
import zlib
from random import Random

YEARS = list(range(2015, 2031))
PER_YEAR = 60
OUT = [
    "housing_benefit", "universal_credit", "working_tax_credit", "child_tax_credit", "income_support",
    "council_tax_reduction", "winter_heating_payment", "pension_credit", "household_net_income",
]
LONDON = ["MERTON", "KINGSTON_UPON_THAMES", "NEWHAM", "WESTMINSTER"]


def adult(r, age, nation, year, route, first):
    works = r.random() < (0.55 if age < 66 else 0.12)
    p = dict(age=age, is_claimant_or_partner=True)
    if works:
        key = r.choice(["employment_income"] * 4 + ["self_employment_income"])
        p[key] = r.choice([-3000, 0]) if key == "self_employment_income" and r.random() < 0.4 else r.randint(10, 300) * 100
        p["hours_worked"] = r.choice([8, 15.9, 16, 20, 30, 37]) * 52
    award = r.choice(["none"] * 5 + ["pip", "pip", "pip", "dla", "dla", "aa", "afip", "sda", "cdp"])
    if award == "pip":
        p["pip_dl_category"] = r.choice(["NONE", "STANDARD", "ENHANCED"])
        p["pip_m_category"] = r.choice(["STANDARD", "ENHANCED"])
    if award == "dla":
        p["dla_sc_category"] = r.choice(["NONE", "LOWER", "MIDDLE", "HIGHER"])
        p["dla_m_category"] = r.choice(["LOWER", "HIGHER"])
    if award in ("aa", "afip", "sda", "cdp"):
        name = dict(aa="attendance_allowance", afip="armed_forces_independence_payment", sda="sda_reported", cdp="child_disability_payment")[award]
        p[name] = r.choice([0, 3000, 5000])
    if award != "none" and r.random() < 0.3:
        p["is_disabled_for_benefits"] = True
    if route == "hb" and first:
        p["housing_benefit_reported"] = 1
        if year < 2025:
            p["working_tax_credit_reported"] = 1
            p["child_tax_credit_reported"] = 1
    if route == "is" and first:
        p.update(housing_benefit_reported=1, income_support_reported=1000, is_carer_for_benefits=True)
    if first and r.random() < 0.6:
        p["council_tax_benefit_reported"] = 100
    if age >= 66:
        p["state_pension_reported"] = r.randint(50, 110) * 100
    return p


def draw(year):
    r = Random(77_000 + year)
    homes = []
    for i in range(PER_YEAR):
        nation = r.choice(["ENGLAND", "LONDON", "SCOTLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
        kind = r.choice(["single", "single", "couple", "couple", "lone parent", "family", "pensioner", "pension couple", "mixed age", "two families", "joint tenants"])
        fams = []
        for f in range(2 if kind in ("two families", "joint tenants") else 1):
            age = r.randint(67, 85) if kind.startswith("pension") else r.randint(56, 64) if kind == "mixed age" else r.randint(19, 64)
            route = r.choice(["hb", "hb", "uc", "is"])
            people = [adult(r, age, nation, year, route, True)]
            if kind in ("couple", "family", "pension couple", "mixed age"):
                other = r.randint(68, 74) if kind == "mixed age" else max(19, age - r.randint(0, 3))
                people.append(adult(r, other, nation, year, route, False))
            if kind in ("family", "lone parent"):
                people[0]["age"] = max(people[0]["age"], 30)
                for _ in range(r.randint(1, 3)):
                    people.append(dict(age=r.randint(0, 15), is_male=r.random() < 0.5, is_claimant_or_partner=False))
            fams.append(dict(route=route, people=people))
        if len(fams) == 2:
            fams[0]["people"][0]["is_household_head"] = True
        tenure = r.choice(["RENT_FROM_COUNCIL", "RENT_FROM_HA", "RENT_FROM_COUNCIL", "RENT_PRIVATELY", "OWNED_OUTRIGHT"])
        homes.append(dict(
            nation=nation, kind=kind, fams=fams, tenure=tenure, rooms=r.choice([0, 1, 2, 2, 3, 3, 4, 5]),
            rent=0 if tenure.startswith("OWN") else r.choice([0, -50, r.randint(20, 150) * 100, r.randint(20, 150) * 100, r.randint(20, 150) * 100]),
            la=r.choice(LONDON), tax=r.choice([0, 1200, 1800]),
        ))
    return homes


def situation(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(homes):
        every = []
        for f, fam in enumerate(h["fams"]):
            m = []
            for j, p in enumerate(fam["people"]):
                n = f"p{i}_{f}_{j}"
                m.append(n)
                s["people"][n] = {k: {year: v} for k, v in p.items()}
            every += m
            b = {"members": m, "would_claim_uc": {year: fam["route"] == "uc"}}
            b.update(claims_universal_credit={year: fam["route"] == "uc"}, would_claim_uc_at_legacy_closure={year: False})
            if f == 1 and h["kind"] == "joint tenants":
                b["liable_for_share_of_household_rent"] = {year: True}
            s["benunits"][f"b{i}_{f}"] = b
        d = {"tenure_type": h["tenure"], "rent": h["rent"], "num_bedrooms": h["rooms"], "council_tax": h["tax"]}
        if h["nation"] == "LONDON":
            d["local_authority"] = h["la"]
        elif h["nation"] == "ENGLAND":
            d["local_authority"] = "MAIDSTONE"
        else:
            d.update(country=h["nation"], region=h["nation"])
        s["households"][f"h{i}"] = {"members": every, **{k: {year: v} for k, v in d.items()}}
    return s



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
        w1 = w4 = wm = (0, None)
        for y in YS:
            e = np.zeros(len(people))
            c1m = np.zeros(len(people))
            pay = np.array([p[0] for p in people], float)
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
                for f, a, b, z, mm, t in zip(full, c1m, c2, prof, m4, e)
            ])
            got4 = np.array(sim.calculate("ni_class_4", y), float)
            d = np.abs(got4 - want)
            bad4 += int((d > 0.03).sum())
            k = int(d.argmax())
            if d[k] > w4[0]:
                w4 = (round(float(d[k]), 2), (y, people[k], round(float(got4[k]), 2), round(float(want[k]), 2)))
            d = np.abs(np.array(sim.calculate("ni_class_4_main", y), float) - m4)
            badm += int((d > 0.03).sum())
        lines.append(f"{label}: of {len(people) * 16}: employee wrong {bad1} {w1}; class4 wrong {bad4} {w4}; c4main wrong {badm}; negative {neg}")
    # Pay that differs by month, limits nil and none.
    for label in ("none", "both upper nil"):
        reform = {k: {"2015-01-01.2030-12-31": v} for k, v in SETS[label].items()}
        sim = Simulation(
            situation={"people": {"p": {"age": {2022: 40, 2026: 40}, "employment_income": {2022: 12000, 2026: 12000}}}},
            **({"reform": reform} if reform else {}),
        )
        for y in (2022, 2026):
            row = []
            for m in range(1, 13):
                sim.set_input("ni_class_1_income", f"{y}-{m:02d}", [700 + 50 * m])
            row = [round(float(sim.calculate("ni_class_1_employee", f"{y}-{m:02d}")[0]), 2) for m in range(1, 13)]
            lines.append(f"uneven {label} {y}: {row}")
    pytest.fail("\n".join(["ORACLE"] + lines), pytrace=False)


VARS = OUT + ["income_tax", "ni_class_1_employee", "ni_class_4", "ni_class_4_main", "ni_class_4_maximum", "national_insurance", "esa_exempt_work_earnings",
    "uc_minimum_income_floor_national_insurance", "pension_credit_self_employment_deductions", "council_tax_reduction_scotland_self_employment_deductions", "carers_allowance", "scottish_child_payment", "total_national_insurance"]


def run_draw(changes):
    import hashlib

    import numpy as np

    from policyengine_uk import Simulation

    cols, digests = [[] for _ in OUT[:-1] + ["total_national_insurance", "household_net_income"]], []
    for year in YEARS:
        reform = {k: {f"{year}-01-01.{year}-12-31": v} for k, v in changes.items()}
        sim = Simulation(situation=situation(draw(year), year), **({"reform": reform} if reform else {}))
        h = hashlib.md5()
        for name in VARS:
            if name in sim.tax_benefit_system.variables:
                h.update(name.encode() + np.round(np.array(sim.calculate(name, year), float), 4).tobytes())
        digests.append(h.hexdigest()[:8])
        for c, name in zip(cols, OUT[:-1] + ["total_national_insurance", "household_net_income"]):
            c += [round(100 * float(x)) for x in sim.calculate(name, year, map_to="household")]
    return cols, digests


def encode(cols):
    raw = b"".join(struct.pack(f"<{len(c)}i", *c) for c in cols)
    raw = b"".join(raw[k::4] for k in range(4))
    text = base64.b85encode(zlib.compress(raw, 9)).decode()
    lines = [text[k:k + 385] for k in range(0, len(text), 385)]
    return "\n".join([f"BEGIN {len(lines)}"] + [f"~{x}" for x in lines] + ["END"])


def test_none():
    import pytest

    cols, digests = run_draw({})
    pytest.fail("DIGESTS " + " ".join(digests) + f" net {sum(cols[-1])}", pytrace=False)


def test_reform():
    import pytest

    cols, digests = run_draw(SETS["both upper nil"])
    pytest.fail(encode(cols), pytrace=False)
