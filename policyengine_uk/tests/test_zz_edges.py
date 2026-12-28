"""Prints results at the limits, for odd entries and for the description's rows, so it always fails."""

import pytest
from policyengine_uk import Simulation
from policyengine_uk.system import system

NEW = "carer_additional_person_payment" in system.variables
MINE = ("carer_additional_people_count", "carer_additional_person_weeks")
PAY = "carer_additional_person_payment"


def sim(year=2026, country="SCOTLAND", reform=None, extra=None, home=None, **me):
    me = {"age": 40, "care_hours": 35, "would_claim_carers_allowance": True, "carer_additional_people_count": 1, **me}
    if not NEW:
        me = {k: v for k, v in me.items() if k not in MINE}
    P = {"p": {k: v if isinstance(v, dict) else {year: v} for k, v in me.items()}}
    P.update(extra or {})
    return Simulation(
        situation={"people": P, "benunits": {"b": {"members": list(P)}},
                   "households": {"h": {"members": list(P), "country": {year: country}, **(home or {})}}},
        **({"reform": reform} if reform else {}),
    )


def get(s, *names, year=2026):
    out = []
    for n in names:
        if n == PAY and not NEW:
            out.append("-")
            continue
        try:
            out.append(f"{float(s.calculate(n, year)[0]):.2f}")
        except Exception as e:
            out.append(f"STOP {type(e).__name__} {str(e)[:60]}")
    return " ".join(out)


THREE = (PAY, "carer_support_payment", "scottish_carer_supplement")


def limits():
    rows = []
    for w in (86.44, 86.45, 86.46):
        rows.append(f"state {w}: " + get(sim(age=70, state_pension=round(52 * w, 2)), *THREE))
        for n in (52, 51, 24, 1, 0):
            rows.append(f"war {w}x{n}: " + get(sim(war_widows_pension=round(n * w, 2), war_widows_pension_weeks=n), *THREE))
        rows.append(f"MA {w}x39: " + get(sim(maternity_allowance=round(39 * w, 2)), *THREE))
    for a in (4495.38, 4495.39, 4495.395, 4495.40, 4495.41):
        rows.append(f"state year {a}: " + get(sim(age=70, state_pension=a), *THREE))
        rows.append(f"war year {a}: " + get(sim(war_widows_pension=a), *THREE))
    for e in (10607.48, 10608, 10608.52):
        rows.append(f"earn {e}: " + get(sim(employment_income=e), *THREE))
    for a in (2247.69, 2247.70, 2247.71):
        rows.append(f"ESA {a}: " + get(sim(esa_contrib=a), *THREE))
    for a in (14, 15, 16):
        rows.append(f"age {a}: " + get(sim(age=a), *THREE))
    for a in (34, 34.99, 35):
        rows.append(f"hours {a}: " + get(sim(care_hours=a), *THREE))
    return rows


def odd():
    rows = []
    for c in (-3, 0, 1, 7, 30):
        rows.append(f"count {c}: " + get(sim(carer_additional_people_count=c), *THREE))
    for w in (-52, -1, 0, 1, 51, 52, 53, 400):
        rows.append(f"weeks {w}: " + get(sim(carer_additional_person_weeks=w), *THREE))
    for v in ("state_pension", "war_widows_pension", "esa_contrib", "carer_support_payment", "carer_support_payment_pre_overlap", "maternity_allowance", "employment_income"):
        for a in (-1000, -0.01, 0):
            rows.append(f"{v} {a}: " + get(sim(age=70 if v == "state_pension" else 40, **{v: a}), *THREE))
    for n in (-5, 60, 0.5, 23.5):
        rows.append(f"war weeks {n}: " + get(sim(war_widows_pension=1000, war_widows_pension_weeks=n), *THREE))
    return rows


def described():
    r = 86.45
    cases = {
        "war 50 all year": dict(war_widows_pension=2600),
        "war 188.15x24": dict(war_widows_pension=24 * 188.15, war_widows_pension_weeks=24),
        "state 50": dict(age=70, state_pension=2600),
        "ESA 95.55x40": dict(esa_contrib=40 * 95.55),
        "mover 13": dict(country="ENGLAND", carer_support_payment=13 * r),
        "SP 87.36 from week 2": dict(age=70, state_pension=51 * 87.36),
        "mover 1 then SP 86.40": dict(country="ENGLAND", age=70, state_pension=51 * 86.40, carer_support_payment=r),
        "earnings 7800": dict(employment_income=7800),
        "award 20 SP 100 from sixth": dict(age=70, state_pension=1500, carer_support_payment_pre_overlap=20 * r),
        "same, paid entered": dict(age=70, state_pension=1500, carer_support_payment_pre_overlap=20 * r, carer_support_payment=5 * r),
        "ESA 75.65x52": dict(esa_contrib=52 * 75.65, age=24),
        "MA 194.32x39": dict(maternity_allowance=39 * 194.32),
        "MA paid and weeks": dict(maternity_allowance=39 * 194.32, carer_support_payment=1123.85, carer_additional_person_weeks=13),
        "mover war 188.15x30 later": dict(country="WALES", carer_support_payment=13 * r, war_widows_pension=30 * 188.15, war_widows_pension_weeks=30),
        "mover war 60x52": dict(country="WALES", carer_support_payment=13 * 26.45, war_widows_pension=52 * 60),
        "mover war 60x26": dict(country="WALES", carer_support_payment=13 * 26.45, war_widows_pension=26 * 60, war_widows_pension_weeks=26),
        "award 20 war 60x20": dict(carer_support_payment_pre_overlap=20 * r, war_widows_pension=20 * 60, war_widows_pension_weeks=20),
        "war 100x26 ESA 95.55x26": dict(esa_contrib=26 * 95.55, war_widows_pension=2600, war_widows_pension_weeks=26),
        "war 100x26 ESA 95.55x10": dict(esa_contrib=955.5, war_widows_pension=2600, war_widows_pension_weeks=26),
        "war 100x26 SP 86.45": dict(age=70, state_pension=4495.4, war_widows_pension=2600, war_widows_pension_weeks=26),
    }
    return [f"{k}: " + get(sim(**v), *THREE) for k, v in cases.items()]


def oxford():
    rows = []
    kids = {f"k{a}": {"age": {2026: a}} for a in (5, 8)}
    for tax in (1800, 4500):
        for count in (0, 1):
            P = {"p": {k: {2026: v} for k, v in dict(age=35, is_carer_for_benefits=True, carers_allowance=0, would_claim_carers_allowance=False, carer_support_payment=1123.85, scottish_carer_supplement=152.10).items()}, **kids}
            if NEW:
                P["p"]["carer_additional_people_count"] = {2026: count}
            s = Simulation(situation={"people": P, "benunits": {"b": {"members": list(P), "would_claim_uc": {2026: True}, "claims_all_entitled_benefits": {2026: True}, "uc_housing_costs_element": {2026: 10000}, "uc_deduction_rate": {2026: 0}}},
                                      "households": {"h": {"members": list(P), "country": {2026: "ENGLAND"}, "local_authority": {2026: "OXFORD"}, "council_tax": {2026: tax}, "savings": {2026: 0}}}})
            rows.append(f"oxford {tax} count {count}: " + get(s, PAY, "oxford_council_tax_reduction", "oxford_council_tax_reduction_universal_credit_income", "universal_credit", "child_benefit", "household_net_income"))
    return rows


def years():
    rows = []
    for y in (2010, 2012, 2014, 2015, 2017, 2019, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028, 2029, 2030, 2031, 2033, 2036):
        for c in ("SCOTLAND", "ENGLAND"):
            rows.append(f"{y} {c}: " + get(sim(y, c, war_widows_pension=1000, war_widows_pension_weeks=20), *THREE, "household_net_income", "gov_spending", "hbai_household_net_income", year=y))
    return rows


def rates():
    rows = []
    for y in range(2023, 2037):
        p = system.parameters(y).gov
        try:
            s = p.social_security_scotland
            rows.append(f"{y}: csp {float(s.carer_support_payment.rate):.4f} extra {float(s.carer_additional_person_payment.rate) if NEW else 0:.4f} limit {float(s.carer_support_payment.earnings_limit):.2f} cpi {float(p.benefit_uprating_cpi):.5f}")
        except Exception as e:
            rows.append(f"{y}: STOP {str(e)[:100]}")
    return rows


def carry():
    rows = []
    s = sim(carer_additional_person_weeks=1)
    rows.append("weeks 1 in 2026: " + " ".join(get(s, PAY, year=y) for y in (2025, 2026, 2027, 2028)))
    s = sim(carer_additional_people_count={2025: 2}, age={2025: 40}, care_hours={2025: 40}, would_claim_carers_allowance={2025: True})
    rows.append("count 2 in 2025: " + " ".join(get(s, PAY, year=y) for y in (2025, 2026, 2027)))
    s = sim(war_widows_pension=24 * 188.15, war_widows_pension_weeks=24)
    rows.append("war 24 in 2026: " + " ".join(get(s, *THREE, year=y) for y in (2026, 2027)))
    return rows


def reforms():
    rows = []
    g = "gov.social_security_scotland."
    for name, r in {
        "csp 0": {g + "carer_support_payment.rate": {"2026": 0}},
        "csp 100": {g + "carer_support_payment.rate": {"2026": 100}},
        "extra 20": {g + "carer_additional_person_payment.rate": {"2026": 20}},
        "extra 0": {g + "carer_additional_person_payment.rate": {"2026": 0}},
        "no simulated": {"gov.contrib.policyengine.disable_simulated_benefits": {"2026": True}},
        "abolish": {"gov.contrib.policyengine.disable_simulated_benefits": {"2026": False}},
    }.items():
        try:
            rows.append(f"{name}: " + get(sim(reform=r, war_widows_pension=24 * 188.15, war_widows_pension_weeks=24, carers_allowance_reported=1000), *THREE, "household_net_income"))
        except Exception as e:
            rows.append(f"{name}: STOP {type(e).__name__} {str(e)[:120]}")
    return rows


def means():
    rows = []
    names = ("housing_benefit", "pension_credit", "council_tax_benefit", "income_tax", "universal_credit", "scottish_child_payment", "benefit_cap_reduction", "household_net_income")
    kid = {"k": {"age": {2026: 6}}}
    for c in (0, 3):
        rows.append(f"pensioner count {c}: " + get(sim(age=70, state_pension=3000, private_pension_income=4000, carer_additional_people_count=c, home={"rent": {2026: 6500}, "council_tax": {2026: 1500}}), *names))
        rows.append(f"family count {c}: " + get(sim(extra=kid, carer_additional_people_count=c, home={"rent": {2026: 9000}, "council_tax": {2026: 1500}}), *names))
    return rows


def last():
    r = 86.45
    net = THREE + ("household_net_income",)
    cases = {
        "award 26 war 188.15x26": dict(carer_support_payment_pre_overlap=26 * r, war_widows_pension=26 * 188.15, war_widows_pension_weeks=26),
        "same, weeks 0": dict(carer_support_payment_pre_overlap=26 * r, war_widows_pension=26 * 188.15, war_widows_pension_weeks=26, carer_additional_person_weeks=0),
        "award 51 war 188.15x51": dict(carer_support_payment_pre_overlap=51 * r, war_widows_pension=51 * 188.15, war_widows_pension_weeks=51),
        "war 188.15x28 ESA 95.55x24": dict(esa_contrib=24 * 95.55, war_widows_pension=28 * 188.15, war_widows_pension_weeks=28),
        "same, weeks 0 ": dict(esa_contrib=24 * 95.55, war_widows_pension=28 * 188.15, war_widows_pension_weeks=28, carer_additional_person_weeks=0),
        "war 188.15x28 ESA 95.55x24 inside it": dict(esa_contrib=24 * 95.55, war_widows_pension=28 * 188.15, war_widows_pension_weeks=28, carer_additional_person_weeks=24),
        "MA alone": dict(maternity_allowance=39 * 194.32),
        "MA paid, weeks": dict(maternity_allowance=39 * 194.32, carer_support_payment=1123.85, carer_additional_person_weeks=13),
        "MA paid, weeks, supplement": dict(maternity_allowance=39 * 194.32, carer_support_payment=1123.85, carer_additional_person_weeks=13, scottish_carer_supplement=152.10),
    }
    rows = [f"{k}: " + get(sim(**v), *net) for k, v in cases.items()]
    both = {"country": {2026: "SCOTLAND", 2027: "SCOTLAND"}}
    rows.append("carry weeks 1: " + " ".join(get(sim(carer_additional_person_weeks=1, home=both), *THREE, year=y) for y in (2026, 2027)))
    rows.append("carry count: " + " ".join(get(sim(home=both), *THREE, year=y) for y in (2026, 2027)))
    return rows


def test_print():
    pytest.fail("\n".join("#last# " + row for row in last()), pytrace=False)
