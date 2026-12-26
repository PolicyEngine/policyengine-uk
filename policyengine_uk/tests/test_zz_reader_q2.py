"""Throwaway: the description's own examples. Not for merging."""

import pytest

SMI = "support_for_mortgage_interest_"
C = SMI + "loan_capital"
W = {"weekly_hours": 35}


def run(year, families, region="SOUTH_EAST", reform=None, extra=()):
    from policyengine_uk import Simulation

    people, units, names = {}, {}, []
    for i, (family, members) in enumerate(families):
        mine = []
        for j, facts in enumerate(members):
            n = f"p{i}_{j}"
            people[n] = {k: {year: v} for k, v in facts.items()}
            mine.append(n)
        units[f"b{i}"] = {"members": mine, **{k: {year: v} for k, v in family.items()}}
        names += mine
    house = {"members": names, "region": {year: region}, "tenure_type": {year: "OWNED_WITH_MORTGAGE"}}
    sim = Simulation(situation=dict(people=people, benunits=units, households={"h": house}), **({"reform": reform} if reform else {}))
    out = [round(float(sim.calculate(SMI + "loan", year)[0]), 2), round(float(sim.calculate(SMI + "non_dependant_deductions", year)[0]), 2)]
    return out + [[round(float(x), 2) for x in sim.calculate(v, year)] for v in extra]


NO = {"would_claim_uc": False}
PC = {"would_claim_uc": False, "would_claim_pc": True}
STAY = {**NO, "would_claim_uc_at_legacy_closure": False}
GO = {**NO, "would_claim_uc_at_legacy_closure": True}
ESA = {"esa_income_reported": 3700, "esa_includes_support_component": False}


def cases():
    yield "UC £6,000 earner, 200k: 7320; UC 1,798.80; max 5,098.80", 2026, [({C: 200_000}, [{"age": 40, "employment_income": 6000}])], {"extra": ("universal_credit", "uc_maximum_amount")}
    yield "UC 100k 2025: 3660", 2025, [({C: 100_000}, [{"age": 40}])], {}
    yield "UC 100k one month insured: 3355", 2025, [({C: 100_000, SMI + "insurance_payments": 305}, [{"age": 40}])], {}
    yield "ESA 100k one week insured: 3589.62", 2025, [({**NO, C: 100_000, SMI + "insurance_payments": 70.38}, [{"age": 40, "esa_income_reported": 6000}])], {}
    yield "UC 120k new claim: 3294", 2026, [({C: 120_000, SMI + "months_on_benefit": 0}, [{"age": 40}])], {"extra": ("universal_credit", "household_net_income")}
    yield "IS from 6 Apr 2024, 100k: 915 (all 3.66%)", 2024, [({**NO, "income_support": 4000, C: 100_000, SMI + "months_on_benefit": 0}, [{"age": 40}])], {}
    for y, r in ((2021, "2.10%"), (2023, "2.76%"), (2024, "3.45%")):
        yield f"PC 100k {y}: {r}", y, [({**PC, C: 100_000}, [{"age": 80}])], {}
    for b in ("income_support", "claimant_or_partner_jsa_income", "claimant_or_partner_esa_income"):
        own = {**NO, b: 4000, C: 200_000}
        yield b + " son away 40k: 734.20", 2025, [(own, [{"age": 50}]), (NO, [{"age": 30, "employment_income": 40_000, **W, "is_away_on_armed_forces_operations": True}])], {}
        yield b + " 22 phase: 7320", 2025, [(own, [{"age": 50}]), ({**NO, "claimant_or_partner_esa_income": 3700, "esa_income": 3700}, [{"age": 22, **ESA, "smi_esa_assessment_phase": True}])], {}
    yield "734.20 example, owner's UC choice omitted: 7320", 2025, [({"income_support": 4000, C: 200_000}, [{"age": 50}]), (NO, [{"age": 30, "employment_income": 40_000, **W}])], {}
    for label, o, a in (("both false: 0", NO, NO), ("adult only: 951.60", {}, NO), ("both omitted: 951.60", {}, {})):
        yield "26k reported IS, 23 ESA, " + label, 2025, [({**o, C: 26_000}, [{"age": 50, "income_support_reported": 4000}]), (a, [{"age": 23, **ESA}])], {}
        yield "26k entered IS, 23 ESA, " + label, 2025, [({**o, "income_support": 4000, C: 26_000}, [{"age": 50}]), (a, [{"age": 23, **ESA}])], {}
    for label, a in (
        ("FT 35k: 2854.80", {"age": 24, "employment_income": 35_000, **W, "is_in_full_time_education": True}),
        ("PT 35k: 0", {"age": 24, "employment_income": 35_000, **W, "is_in_full_time_education": False, "current_education": "TERTIARY"}),
        ("leaver 19 35k: 0", {"age": 19, "employment_income": 35_000, **W}),
        ("PT 9k: 1794", {"age": 24, "employment_income": 9_000, **W}),
        ("PT 11k: 418.60", {"age": 24, "employment_income": 11_000, **W}),
    ):
        yield "PC 78k " + label, 2026, [({**PC, C: 78_000}, [{"age": 75}]), ({}, [a])], {}
    yield "PC 100k, sister 78 with 20k pension: 2599.20", 2026, [({**PC, C: 100_000}, [{"age": 75}]), ({}, [{"age": 78, "private_pension_income": 20_000}])], {}
    for n, want in (("SOUTH_EAST", (0, 241.60, 1474.77)), ("NORTHERN_IRELAND", (0, 500.06, 3052.43))):
        for d, x in zip((26_000, 57_000, 200_000), want):
            yield f"ESA {n} {d} adult 23 ESA: {x}", 2026, [({**STAY, C: d}, [{"age": 50, "esa_income_reported": 4000}]), (GO, [{"age": 23, **ESA}])], {"region": n}
    for n, want in (("SOUTH_EAST", (224.21, 491.54, 1724.71)), ("NORTHERN_IRELAND", (464.07, 1017.38, 3569.75))):
        for d, x in zip((26_000, 57_000, 200_000), want):
            yield f"ESA {n} {d} adult 23 on UC already: {x}", 2026, [({**STAY, C: d}, [{"age": 50, "esa_income_reported": 4000}]), ({"would_claim_uc": True}, [{"age": 23}])], {"region": n}
    esa = ({**STAY, C: 200_000}, [{"age": 50, "esa_income_reported": 4000}])
    yield "ESA 26k adult phase: 224.21", 2026, [({**STAY, C: 26_000}, esa[1]), (GO, [{"age": 23, **ESA, "smi_esa_assessment_phase": True}])], {}
    yield "ESA 200k two adults: 1224.83", 2026, [esa, (GO, [{"age": 23, **ESA}]), (GO, [{"age": 24, **ESA}])], {}
    yield "ESA 200k + PC co-owner 200k higher limit: 1599.74", 2026, [esa, ({**PC, C: 200_000, SMI + "higher_limit_override": 1}, [{"age": 75}]), (GO, [{"age": 23, **ESA}])], {}
    for o in (1, -1):
        yield f"PC co-owner's own loan, override {o} (7320 stated)", 2026, [({**PC, C: 200_000, SMI + "higher_limit_override": o}, [{"age": 75}]), esa, (GO, [{"age": 23, **ESA}])], {}
    for n, x in (("SOUTH_EAST", "7320, law 5709.47"), ("NORTHERN_IRELAND", "7320, law 3986.57")):
        yield f"ESA->UC {n} worker 40k: {x}", 2026, [({**GO, C: 200_000}, esa[1]), (NO, [{"age": 30, "employment_income": 40_000, **W}])], {"region": n}
        yield f"ESA stays {n} worker 40k operations: 114.18 GB", 2026, [esa, (NO, [{"age": 30, "employment_income": 40_000, **W}])], {"region": n}
    yield "NI 100k two 24s JSA, CTC: 1784.88", 2026, [({**STAY, C: 100_000}, esa[1]), (GO, [{"age": 24, "jsa_income_reported": 3700}]), (GO, [{"age": 24, "child_tax_credit_reported": 3000}])], {"region": "NORTHERN_IRELAND"}
    yield "SCOT 26k three closed: 224.21", 2026, [({**STAY, C: 26_000}, esa[1]), (GO, [{"age": 24, "jsa_income_reported": 3700}]), (GO, [{"age": 23, "child_tax_credit_reported": 3000}]), (GO, [{"age": 22, "income_support_reported": 3000}])], {"region": "SCOTLAND"}
    yield "NI PC 100k, under 25 ESA->UC, 30 worker?: 3660 or 2599.20", 2026, [({**PC, C: 100_000}, [{"age": 75}]), (GO, [{"age": 23, **ESA}]), (NO, [{"age": 30}])], {"region": "NORTHERN_IRELAND"}
    two = {**PC, C: 200_000, SMI + "higher_limit_override": 1}
    one = {**PC, C: 100_000, "share_of_household_rent": 0.5}
    w = ({"share_of_household_rent": 0.5}, [{"age": 35, "employment_income": 40_000, **W}])
    yield "rent share, first owner: 3660", 2026, [(one, [{"age": 75}]), (two, [{"age": 75}]), w], {}
    yield "rent share, second owner: 484.60", 2026, [(two, [{"age": 75}]), (one, [{"age": 75}]), w], {}
    yield "son in mother's unit 40k: ded 6835.40", 2026, [({**PC, C: 200_000, SMI + "higher_limit_override": 1}, [{"age": 75, "is_claimant_or_partner": True}, {"age": 30, "is_claimant_or_partner": False, "employment_income": 40_000, **W}])], {}
    yield "PC 200k higher, child 35k: 484.60", 2026, [(two, [{"age": 75}]), ({}, [{"age": 24, "employment_income": 35_000, **W}])], {}
    yield "NI PC 100k two FT students omitted: 1538.40", 2026, [({**PC, C: 100_000}, [{"age": 75}]), (NO, [{"age": 20}]), (NO, [{"age": 21}])], {"region": "NORTHERN_IRELAND"}
    yield "adult son's UC only: 0", 2026, [({"would_claim_uc": True, C: 100_000}, [{"age": 50, "is_claimant_or_partner": True, "savings": 20_000}, {"age": 30, "is_claimant_or_partner": False}])], {"extra": ("universal_credit",)}
    # Not in the description: own benefit unit, and a phase that lasts 13 weeks.
    for o, fam in (("PC", {**PC, C: 26_000}), ("ESA stay", {**STAY, C: 26_000})):
        for phase in (True, False):
            facts = {"age": 75} if o == "PC" else {"age": 50, "esa_income_reported": 4000}
            yield f"own unit {o} 26k, adult 24 ESA phase {phase}", 2026, [(fam, [{**facts, "is_claimant_or_partner": True}, {"age": 24, "is_claimant_or_partner": False, **ESA, "smi_esa_assessment_phase": phase}])], {}
    for d in (26_000, 100_000, 200_000):
        for phase in (True, False):
            yield f"IS {d} 2025, 23 ESA, phase entered {phase}", 2025, [({**NO, "income_support": 4000, C: d}, [{"age": 50}]), ({**NO, "claimant_or_partner_esa_income": 3700, "esa_income": 3700}, [{"age": 23, **ESA, "smi_esa_assessment_phase": phase}])], {}


def test_description():
    lines = []
    for name, year, families, k in cases():
        try:
            lines.append(f"QQ {name} => {run(year, families, **k)}")
        except Exception as e:
            lines.append(f"QQ {name} => {type(e).__name__} {str(e)[:120]}")
    pytest.fail("\n".join(lines), pytrace=False)
