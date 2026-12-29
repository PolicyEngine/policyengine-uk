"""Housing Benefit, SI 2006/213 Schs 3 and 4, SR 2006/405 Schs 4 and 5."""

import pytest

from policyengine_uk import Simulation

LCW = "housing_benefit_claimant_has_limited_capability_for_work"
CONDITION = "meets_housing_benefit_additional_earnings_disregard_conditions"


def claim(
    year,
    claimant=None,
    *,
    earnings=10400,
    hours=16,
    pension=0,
    rent=3500,
    region="LONDON",
    limited=None,
    main_phase=True,
):
    single = year == 2016 and region == "SINGLE"
    historical = year <= 2018 and not single
    recipient = dict(
        age=45,
        housing_benefit_reported=1,
        esa_contrib_reported=5311.80 if single else 5701.80 if historical else 7308.60,
        esa_includes_support_component=not single,
        private_pension_income=pension,
    )
    people = {"recipient": recipient}
    family = {"would_claim_uc": False}
    if single:
        region = "LONDON"
        recipient.update(is_disabled_for_benefits=True, pip_m=1133.60)
        if main_phase:
            family["housing_benefit_has_main_phase_esa"] = True
    else:
        family["is_married"] = True
        worker = {"age": 44, "hours_worked": hours * 52}
        if historical:
            worker.update(employment_income=7800)
        else:
            worker.update(
                is_disabled_for_benefits=True,
                pip_m=1518.40,
                self_employment_income=earnings,
            )
        people["worker"] = worker
    if claimant:
        people[claimant]["is_housing_benefit_claimant"] = True
    if limited is not None:
        family[LCW] = limited

    def dated(values):
        return {k: {year: v} for k, v in values.items()}

    home = dict(
        region=region, tenure_type="RENT_FROM_COUNCIL", num_bedrooms=1, rent=rent
    )
    simulation = Simulation(
        situation={
            "people": {name: dated(values) for name, values in people.items()},
            "benunits": {"family": {"members": list(people), **dated(family)}},
            "households": {"home": {"members": list(people), **dated(home)}},
        }
    )
    return lambda name="housing_benefit": float(simulation.calculate(name, year)[0])


@pytest.mark.parametrize("name", [None, "recipient"])
def test_confirmed_work_group(name):
    result = claim(2016, name, region="SINGLE", pension=2080, rent=6000)
    # Sch 3 paras 21–25 and reg 71.
    assert result("housing_benefit_applicable_amount") == pytest.approx(
        (73.10 + 29.05) * 52
    )
    assert result() == pytest.approx(6000 - 0.65 * 2080)
    unconfirmed = claim(
        2016, name, region="SINGLE", pension=2080, rent=6000, main_phase=False
    )
    assert unconfirmed("housing_benefit_applicable_amount") == pytest.approx(73.10 * 52)


@pytest.mark.parametrize("earnings", [1800, 1929.19, 1929.20, 1929.21, 10400])
@pytest.mark.parametrize("hours", [15, 16, 30])
def test_personal_work_condition(earnings, hours):
    rent, pension = (3500, 0) if earnings == 10400 else (6000, 4160)
    results = [
        claim(2025, name, earnings=earnings, hours=hours, pension=pension, rent=rent)
        for name in (None, "recipient", "worker")
    ]
    # Sch 4 para 17: at least the sum of both disregards.
    deduction = (37.10 if hours >= 16 and earnings >= 1929.20 else 20) * 52
    income = 7308.60 + pension + earnings - deduction
    for result, extra in zip(results, (48.50 + 30.25, 48.50 + 30.25, 61.65)):
        assert result("housing_benefit_applicable_income_disregard") == pytest.approx(
            deduction, abs=0.01
        )
        taper = 0.65 * max(0, income - (144.65 + extra) * 52)
        # At 15 hours and £10,400, the named worker gets £0 because
        # 65% of (£16,668.60 - £10,727.60) is £3,861.65 against £3,500 rent.
        assert result() == pytest.approx(max(0, rent - taper), abs=0.01)
    assert results[0]() == max(results[1](), results[2]())


@pytest.mark.parametrize("region", ["LONDON", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("year", [2016, 2017, 2018])
def test_different_members(region, year):
    results = [
        claim(year, name, region=region, rent=6000)
        for name in (None, "recipient", "worker")
    ]
    # November 2017 (GB), September 2018 (NI): most of each fiscal year.
    shared = year <= 2017
    for result in results:
        assert bool(result(CONDITION)) == shared
    if region == "NORTHERN_IRELAND" and year == 2017:
        assert results[0]() == pytest.approx(6000 - 0.65 * (11572.60 - 9061), abs=0.01)
    assert results[0]() == max(results[1](), results[2]())


@pytest.mark.parametrize("limited", [False, True, None])
def test_selected_claim(limited):
    facts = dict(rent=10000)
    support = claim(2024, "recipient", **facts)()
    ordinary = claim(2024, "worker", **facts)()
    # Sch 3 paras 13(9), 15 and 26.
    assert support > ordinary
    assert claim(2024, limited=limited, **facts)() == (
        ordinary if limited is False else support
    )
