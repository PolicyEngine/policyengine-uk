"""Reader's throwaway check of documentation claims. Not for merging."""

import numpy as np
import pytest

from policyengine_uk import Simulation


def one(person, year=2026, benunit=None, household=None, others=None, reform=None):
    people = {"person": person, **(others or {})}
    s = {
        "people": {n: {k: {year: v} for k, v in p.items()} for n, p in people.items()},
        "benunits": {"b": {"members": list(people), **{k: {year: v} for k, v in (benunit or {}).items()}}},
        "households": {"h": {"members": list(people), **{k: {year: v} for k, v in (household or {}).items()}}},
    }
    return Simulation(situation=s, reform=reform)


def val(sim, v, year=2026):
    return np.round(np.asarray(sim.calculate(v, year), dtype=float), 2).tolist()


def test_gains():
    out = []
    p = {"age": 45, "employment_income": 100_000, "capital_gains": 200_000}
    both = {"gov.hmrc.cgt.higher_rate": {"2026": 0.45}, "gov.hmrc.cgt.additional_rate": {"2026": 0.45}}
    high = {"gov.hmrc.cgt.higher_rate": {"2026": 0.45}}
    e = "gov.simulation.capital_gains_responses.elasticity"
    for name, r in {
        "base": None,
        "both": both,
        "both static": {**both, e: {"2026": 0}},
        "both 1.5": {**both, e: {"2026": 1.5}},
        "both 3.6": {**both, e: {"2026": 3.6}},
        "higher only": high,
        "higher only static": {**high, e: {"2026": 0}},
    }.items():
        sim = one(p, reform=r)
        out.append(f"G {name}: tax {val(sim, 'capital_gains_tax')} gains {val(sim, 'capital_gains')} net {val(sim, 'household_net_income')}")
    pytest.fail("\n".join(out), pytrace=False)


def test_tax_credits():
    out = []
    v = ["would_claim_CTC", "is_CTC_eligible", "CTC_child_element", "CTC_family_element", "child_tax_credit", "working_tax_credit", "tax_credits"]
    kid = {"kid": {"age": 5}}
    for year in (2018, 2024):
        for name, p in {
            "no report": {"age": 30, "employment_income": 9000, "weekly_hours": 30},
            "reports WTC": {"age": 30, "employment_income": 9000, "weekly_hours": 30, "working_tax_credit_reported": 2000},
            "reports CTC": {"age": 30, "employment_income": 9000, "weekly_hours": 30, "child_tax_credit_reported": 2000},
        }.items():
            for flag in ({}, {"claims_all_entitled_benefits": True, "would_claim_uc": False}):
                sim = one(p, year, others=kid, benunit=flag)
                out.append(f"T {year} {name} flag={bool(flag)}: " + " ".join(f"{x}={val(sim, x, year)[0]:g}" for x in v))
    pytest.fail("\n".join(out), pytrace=False)


def test_housing_benefit_in_accommodation():
    out = []
    for age in (30, 75):
        for acc in (False, True):
            sim = one({"age": age}, benunit={"in_specified_or_temporary_accommodation": acc}, household={"rent": 6000, "tenure_type": "RENT_FROM_COUNCIL"})
            out.append(f"H age {age} accommodation {acc}: HB {val(sim, 'housing_benefit')} eligible {val(sim, 'housing_benefit_eligible')} UC {val(sim, 'universal_credit')} IS {val(sim, 'income_support')}")
    pytest.fail("\n".join(out), pytrace=False)


def test_carers():
    out = []
    path = "gov.dwp.carers_allowance.pension_contribution_deduction_rate"
    for region in ("SCOTLAND", "LONDON"):
        for reform in (None, {path: {"2026": 1.0}}):
            sim = one({"age": 40, "care_hours": 40, "employment_income": 12_800, "employee_pension_contributions": 2_800}, household={"region": region}, reform=reform)
            out.append(f"C {region} {'share 1' if reform else 'share .5'}: earnings {val(sim, 'carers_allowance_earnings')} CSP {val(sim, 'carer_support_payment')} CA {val(sim, 'carers_allowance')}")
    for extra in ({}, {"cares_for_severely_disabled_person": False}, {"cares_for_severely_disabled_person": False, "carers_allowance_reported": 4000}, {"age": 15}, {"age": 15.9}, {"age": 16}):
        sim = one({"age": 40, "care_hours": 40, **extra}, household={"region": "SCOTLAND"})
        out.append(f"C {extra}: CSP {val(sim, 'carer_support_payment')}")
    for age in (40, 70):
        sim = one({"age": age, "care_hours": 40, "self_employment_income": 20_000}, household={"region": "SCOTLAND"})
        out.append(f"C self-employed age {age}: CA earnings {val(sim, 'carers_allowance_earnings')} C4 {val(sim, 'ni_class_4')}")
    pytest.fail("\n".join(out), pytrace=False)


def test_esa_and_wages():
    out = []
    for region in ("LONDON", "NORTHERN_IRELAND"):
        for year in (2025, 2026, 2027):
            sim = one({"age": 40, "esa_income_reported": 5000}, year, household={"region": region}, benunit={"would_claim_uc": False})
            out.append(f"E ESA {region} {year} {val(sim, 'esa_income', year)}")
    up = {"gov.hmrc.minimum_wage.non_apprentice[4].amount": {"2026": 30}}
    for r in (None, up):
        try:
            sim = one({"age": 40, "employment_income": 15_000, "weekly_hours": 40}, reform=r)
            out.append(f"E wage reform {bool(r)}: pay {val(sim, 'employment_income')} net {val(sim, 'household_net_income')} minimum {val(sim, 'minimum_wage')}")
        except Exception as error:
            out.append(f"E wage reform {bool(r)}: {error!r}"[:300])
    for esa in (0, 5000):
        sim = one({"age": 22, "housing_benefit_reported": 3000, "esa_contrib_reported": esa, "esa_income_reported": 0}, 2024, household={"rent": 6000, "tenure_type": "RENT_FROM_COUNCIL"}, benunit={"would_claim_uc": False})
        out.append(f"E HB single 22 ESA {esa}: applicable {val(sim, 'housing_benefit_applicable_amount', 2024)} adjustment {val(sim, 'housing_benefit_main_phase_esa_allowance_adjustment', 2024)}")
    pytest.fail("\n".join(out), pytrace=False)


def test_growth():
    from policyengine_uk.system import system

    g = system.parameters.gov.economic_assumptions.yoy_growth
    out = []
    for y in range(2024, 2034):
        p = g.ons.private_rental_prices(y)
        out.append(f"P {y} rent London {p['LONDON']} Wales {p['WALES']} UK {p['UNITED_KINGDOM']} social {g.obr.social_rent(y)} earnings {g.obr.average_earnings(y)} cpi {g.obr.consumer_price_index(y)}")
    pytest.fail("\n".join(out), pytrace=False)
