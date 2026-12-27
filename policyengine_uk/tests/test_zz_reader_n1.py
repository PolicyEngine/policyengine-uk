"""Throwaway comparison on made-up homes. Not for merging."""

import random

YEARS = [2015, 2018, 2021, 2023, 2024, 2025]
PER_YEAR = 700
RATES = {  # DWP benefit and pension rates, weekly
    #      pa     couple  dp1    dp2    carer  ca     sda    ma      sdp   up
    2015: (73.10, 114.85, 32.25, 45.95, 34.60, 62.10, 85.80, 139.58, 61.85, 0.76),
    2018: (73.10, 114.85, 33.55, 47.80, 36.00, 64.60, 89.25, 145.18, 64.30, 0.79),
    2021: (74.70, 117.40, 35.10, 50.05, 37.70, 67.60, 93.40, 151.97, 67.30, 0.83),
    2023: (84.80, 133.30, 39.85, 56.80, 42.75, 76.75, 106.00, 172.48, 76.40, 0.94),
    2024: (90.50, 142.25, 42.50, 60.60, 45.60, 81.90, 113.10, 184.03, 81.50, 1.0),
    2025: (92.05, 144.65, 43.20, 61.65, 46.40, 83.30, 115.00, 187.18, 82.90, 1.02),
}


def draw(year):
    r = random.Random(1000 + year)
    ma_flat, up = RATES[year][7], RATES[year][9]
    out = []
    for _ in range(PER_YEAR):
        kind = r.choices(["lone", "lonecarer", "carer", "couple"], [55, 8, 20, 17])[0]
        f = dict(kind=kind, nation=r.choices(["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"], [70, 12, 10, 8])[0])
        n = 2 if kind == "couple" else 1
        f["carer"] = kind != "lone"
        f["claims"] = f["carer"] and r.random() < 0.7
        f["old_partner"] = kind == "couple" and r.random() < 0.08
        adults = []
        for i in range(n):
            a = dict(age=r.randint(26, 58), iidb=0, ma=0, weeks=0, afcs=0, gip=0, mob=0, wwp=0, supp=0, sda=0, wpa=0, ib=0, ibl=0, emp=0, se=0, dis="", flag=False)
            if r.random() < 0.18:
                a["dis"] = r.choices(["pipm", "pipd", "dlam", "blind"], [45, 30, 20, 5])[0]
                a["flag"] = r.random() < 0.5
            if r.random() < 0.02:
                a["ib"] = round(r.uniform(60, 100) * up) * 52
                a["ibl"] = int(r.random() < 0.7)
            if r.random() < 0.22:
                a["emp"] = r.choice([5, 10, 16, 20, 21, 30, 45, 60, 80]) * 52
            if r.random() < 0.04:
                a["se"] = r.choice([-60, -20, 10, 40]) * 52
            adults.append(a)
        for _k in range(r.choices([0, 1, 2], [8, 78, 14])[0]):
            a = r.choice(adults)
            p = r.choices(["iidb", "ma", "afcs", "wwp", "sda", "wpa"], [35, 22, 20, 10, 7, 6])[0]
            if p == "iidb":
                a["iidb"] = round(r.choices([22, 44.3, 66.45, 88.6, 110.75, 132.9, 155], [12, 38, 22, 12, 8, 5, 3])[0] * up * 52, 2)
            elif p == "ma" and a["age"] < 46:
                a["marate"] = ma_flat if r.random() < 0.8 else r.randint(27, int(ma_flat))
                start = r.randint(-38, 51)
                a["weeks"] = min(52, start + 39) - max(0, start)
                a["ma"] = round(a["marate"] * a["weeks"], 2)
            elif p == "afcs":
                w = r.choices([10, 48, 72, 96, 120, 145, 170], [4, 34, 26, 16, 10, 6, 4])[0] * up
                x = r.random()
                a["afcs"] = round(w * 52, 2)
                if w > 80 * up and x < 0.25:
                    a["mob"] = round(84.55 * up * 52, 2)
                    a["afcs"] = round(a["afcs"] + a["mob"], 2)
                elif x > 0.95:
                    a["gip"] = round(a["afcs"] / 2, 2)
            elif p == "wwp" and kind != "couple":
                w = r.choice([42.69, 60, 80, 100, 120, 140, 178])
                a["wwp"] = round(w * up * 52, 2)
                if r.random() < 0.25:
                    a["supp"] = round(119.23 * up * 52, 2)
                    a["wwp"] = round(a["wwp"] + a["supp"], 2)
            elif p == "sda" and a["age"] > 38 and not a["ib"]:
                a["sda"] = 1
            elif p == "wpa" and kind.startswith("lone") and not a["wwp"]:
                a["wpa"] = r.choice([10, 60, 100, 110]) * 52
        f["adults"] = adults
        out.append(f)
    return out


def person(a, claimant, f, details):
    p = dict(
        age=a["age"], iidb_reported=a["iidb"], maternity_allowance_reported=a["ma"],
        afcs_reported=a["afcs"], war_widows_pension_reported=a["wwp"], sda_reported=a["sda"],
        widowed_parents_allowance_reported=a["wpa"], incapacity_benefit_reported=a["ib"],
        employment_income=a["emp"], self_employment_income=a["se"],
        is_disabled_for_benefits=a["flag"] and bool(a["dis"]), is_blind=a["dis"] == "blind",
        pip_m_category="STANDARD" if a["dis"] == "pipm" else "NONE",
        pip_dl_category="STANDARD" if a["dis"] == "pipd" else "NONE",
        dla_m_category="LOWER" if a["dis"] == "dlam" else "NONE",
        care_hours=36 if claimant and f["carer"] else 0,
        would_claim_carers_allowance=bool(claimant and f["claims"]),
        income_support_reported=1000 if claimant else 0,
        is_claimant_or_partner=True,
    )
    if details:
        p.update(
            maternity_allowance_weeks=a["weeks"] if a["ma"] else -1,
            war_widows_supplementary_pension=a["supp"], war_pension_mobility_supplement=a["mob"],
            afcs_guaranteed_income_payment=a["gip"],
            incapacity_benefit_long_term=a["ibl"] if a["ib"] else -1,
        )
    return p


def simulate(year, families, details, known):
    from policyengine_uk import Simulation

    people, units, homes = {}, {}, {}
    for i, f in enumerate(families):
        names = []
        for j, a in enumerate(f["adults"]):
            q = person(a, j == 0, f, details)
            if j and f["old_partner"]:
                q["age"] = 72
            if j == 0 and f["old_partner"]:
                q["age"] = 60
            people[f"a{i}_{j}"] = q
            names.append(f"a{i}_{j}")
        if f["kind"].startswith("lone"):
            k = person(dict(f["adults"][0], age=2, iidb=0, ma=0, weeks=0, afcs=0, gip=0, mob=0, wwp=0, supp=0, sda=0, wpa=0, ib=0, emp=0, se=0, dis="", flag=False), False, f, details)
            k["is_claimant_or_partner"] = False
            people[f"c{i}"] = k
            names.append(f"c{i}")
        units[f"b{i}"] = dict(members=names, would_claim_IS=True, would_claim_uc=False, would_claim_pc=False)
        homes[f"h{i}"] = dict(members=names, country=f["nation"])
    y = lambda d: {k: (v if k == "members" else {year: v}) for k, v in d.items() if k == "members" or k in known}
    return Simulation(situation=dict(people={k: y(v) for k, v in people.items()}, benunits={k: y(v) for k, v in units.items()}, households={k: y(v) for k, v in homes.items()}))


def named():
    """name, year, people, benunit extras, household extras"""
    N = []
    lone = dict(age=35, income_support_reported=4706)
    kid = dict(age=3)
    car = dict(age=35, care_hours=35, income_support_reported=4706)
    nocl = dict(car, would_claim_carers_allowance=False)

    def add(name, year, *people, nation="ENGLAND", **house):
        N.append((name, year, people, nation, house))

    add("afcs5000", 2024, dict(lone, afcs_reported=5000), kid)
    add("afcs5000NI", 2024, dict(lone, afcs_reported=5000), kid, nation="NORTHERN_IRELAND")
    add("iidb5000", 2024, dict(lone, iidb_reported=5000), kid)
    add("iidb5000Sco", 2024, dict(lone, iidb_reported=5000), kid, nation="SCOTLAND")
    add("supp-out", 2024, dict(nocl, war_widows_pension_reported=8419.84))
    add("supp-in", 2024, dict(nocl, war_widows_pension_reported=8419.84, war_widows_supplementary_pension=6199.96))
    add("sda", 2024, dict(lone, sda_reported=1), kid)
    add("gip-out", 2024, dict(lone, afcs_reported=1040), kid)
    add("mob-out", 2024, dict(lone, afcs_reported=178.55 * 52), kid)
    add("mob-in", 2024, dict(lone, afcs_reported=178.55 * 52, war_pension_mobility_supplement=84.55 * 52), kid)
    add("ma20-out", 2024, dict(lone, maternity_allowance_reported=184.03 * 20), kid)
    add("ma20-in", 2024, dict(lone, maternity_allowance_reported=184.03 * 20, maternity_allowance_weeks=20), kid)
    add("mix25sda", 2025, dict(nocl, age=60, sda_reported=1), dict(age=70))
    add("mix24war", 2024, dict(nocl, age=60, afcs_reported=2444), dict(age=70))
    add("wpaDis", 2024, dict(nocl, employment_income=780, widowed_parents_allowance_reported=3600, is_disabled_for_benefits=True))
    add("cplLoss", 2024, dict(nocl, employment_income=1560, self_employment_income=-200, widowed_parents_allowance_reported=5000), dict(age=36))
    add("wpaNeg", 2024, dict(lone, widowed_parents_allowance_reported=-100), kid)
    for w in (42.69, 60, 81.90, 100, 118, 120, 146.10, 178):
        add(f"caWWP{w}", 2024, dict(car, war_widows_pension_reported=w * 52))
    for w in (42.69, 100):
        add(f"caWWPin{w}", 2024, dict(car, war_widows_pension_reported=w * 52, carers_allowance=max(0, 81.90 - w) * 52))
    add("cspWWP100", 2025, dict(car, war_widows_pension_reported=5200), nation="SCOTLAND")
    add("csp0", 2025, dict(car), nation="SCOTLAND")
    add("caWWP100loneP", 2024, dict(car, war_widows_pension_reported=5200), kid)
    add("sdaWWP60", 2024, dict(lone, sda_reported=1, war_widows_pension_reported=3120), kid)
    for m in (45, 56, 70, 110):
        add(f"lowMA{m}pip", 2024, dict(lone, maternity_allowance_reported=m * 39, pip_m_category="STANDARD"), kid)
    add("lowMA56pip-in", 2024, dict(lone, maternity_allowance_reported=56 * 39, maternity_allowance_weeks=39, pip_m_category="STANDARD"), kid)
    add("lowMA56pipflag", 2024, dict(lone, maternity_allowance_reported=56 * 39, pip_m_category="STANDARD", is_disabled_for_benefits=True), kid)
    add("lowMA56", 2024, dict(lone, maternity_allowance_reported=56 * 39), kid)
    add("lowMA56carerpay", 2024, dict(nocl, maternity_allowance_reported=56 * 39, would_claim_carers_allowance=True, employment_income=1040))
    add("ibUnknown", 2024, dict(lone, iidb_reported=1000, incapacity_benefit_reported=3000), kid)
    add("ibLong", 2024, dict(lone, iidb_reported=1000, incapacity_benefit_reported=3000, incapacity_benefit_long_term=1), kid)
    H = dict(rent=7800, tenure_type="RENT_FROM_COUNCIL", council_tax=1500)
    hb = dict(housing_benefit_reported=1)
    add("rentIIDBpip", 2024, dict(nocl, iidb_reported=7200, pip_m_category="STANDARD", **hb), **H)
    add("rentIIDBpipflag", 2024, dict(nocl, iidb_reported=7200, pip_m_category="STANDARD", is_disabled_for_benefits=True, **hb), **H)
    add("rentIIDB", 2024, dict(nocl, iidb_reported=7200, **hb), **H)
    add("rentWWP", 2024, dict(nocl, war_widows_pension_reported=9256, **hb), **H)
    add("lossP3", 2024, dict(lone, employment_income=3000, self_employment_income=-3000, iidb_reported=1), kid)
    add("carerPay", 2024, dict(car, employment_income=1040, afcs_reported=1040))
    add("cplCarerPay", 2024, dict(car, employment_income=1560, iidb_reported=2303.6), dict(age=36, employment_income=1000))
    add("caMA39", 2024, dict(car, maternity_allowance_reported=184.03 * 39))
    add("gap27", 2024, dict(car, age=62, war_widows_pension_reported=5000), dict(age=35))
    add("wtcDis", 2024, dict(car, iidb_reported=2303.6, employment_income=1040, is_disabled_for_benefits=False), dict(age=36, dla_sc_category="LOWER"))
    return N


def test_dump():
    import base64
    import struct
    import zlib

    import pytest
    from policyengine_uk import Simulation

    lines = []
    probe = Simulation(situation=dict(people=dict(a=dict(age={2024: 30}))))
    known = set(probe.tax_benefit_system.variables)
    wanted = ["income_support", "income_support_applicable_amount", "income_support_applicable_income", "income_support_earnings_disregard", "carers_allowance", "carer_support_payment", "housing_benefit", "council_tax_benefit", "targeted_childcare_entitlement", "household_net_income"]
    wanted = [w for w in wanted if w in known]
    lines.append("cols " + " ".join(wanted))
    row = []
    for name, year, people, nation, house in named():
        names = [f"p{i}" for i in range(len(people))]
        skipped = [k for p in people for k in p if k not in known]
        s = Simulation(situation=dict(
            people={n: {k: {year: v} for k, v in p.items() if k in known} for n, p in zip(names, people)},
            benunits=dict(b=dict(members=names, would_claim_IS={year: True}, would_claim_uc={year: False}, would_claim_pc={year: False})),
            households=dict(h=dict(members=names, country={year: nation}, **{k: {year: v} for k, v in house.items()})),
        ))
        v = [round(float(s.calculate(w, year).sum()), 2) for w in wanted]
        row.append(f"{name}{'*' if skipped else ''}:" + ",".join(f"{x:g}" if x == int(x) else f"{x:.2f}" for x in v))
        if len(row) == 3:
            lines.append(" | ".join(row))
            row = []
    lines.append(" | ".join(row))
    # Two families in one simulation, sda supplied directly for the other one.
    if True:
        s = Simulation(situation=dict(
            people=dict(a=dict(age={2024: 35}, income_support_reported={2024: 4706}, sda_reported={2024: 1}), k=dict(age={2024: 3}), o=dict(age={2024: 40}, sda={2024: 0})),
            benunits=dict(b=dict(members=["a", "k"], would_claim_IS={2024: True}, would_claim_uc={2024: False}), c=dict(members=["o"])),
            households=dict(h=dict(members=["a", "k", "o"])),
        ))
        lines.append("3350 " + str(s.calculate("income_support", 2024).tolist()))
    # An amount entered for 2024 and read in 2025.
    s = Simulation(situation=dict(
        people=dict(a={k: {2024: v} for k, v in dict(age=35, care_hours=35, would_claim_carers_allowance=False, income_support_reported=4706, war_widows_pension_reported=8419.84, war_widows_supplementary_pension=6199.96, maternity_allowance_reported=0).items() if k in known}),
        benunits=dict(b=dict(members=["a"], would_claim_IS={2024: True}, would_claim_uc={2024: False})),
        households=dict(h=dict(members=["a"])),
    ))
    lines.append("uprate " + str([float(s.calculate(v, 2025)[0]) for v in ("war_widows_pension", "war_widows_supplementary_pension", "income_support") if v in known]))
    vals = []
    for year in YEARS:
        fam = draw(year)
        for details in ([False, True] if "maternity_allowance_weeks" in known else [False]):
            s = simulate(year, fam, details, known)
            for w in ("income_support",):
                x = s.calculate(w, year)
                assert len(x) == PER_YEAR
                vals += [int(round(float(z) * 100)) for z in x]
            if not details:
                lines.append(f"{year} netsum {float(s.calculate('household_net_income', year).sum()):.0f} is {float(x.sum()):.0f} aa {float(s.calculate('income_support_applicable_amount', year).sum()):.2f} sdp {float(s.calculate('severe_disability_premium', year).sum()):.2f} edp {float(s.calculate('enhanced_disability_premium', year).sum()):.2f} elig {int(s.calculate('income_support_eligible', year).sum())}")
    raw = b"".join(struct.pack("<i", v)[:3] for v in vals)
    planes = b"".join(raw[i::3] for i in range(3))
    text = base64.b85encode(zlib.compress(planes, 9)).decode()
    lines.append(f"DATA {len(vals)} {len(text)}")
    lines += ["~" + text[i : i + 380] for i in range(0, len(text), 380)]
    pytest.fail("\n" + "\n".join(lines), pytrace=False)
