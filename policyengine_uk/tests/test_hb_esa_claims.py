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
    # SR 2006/405 Sch 5 para 17(2)(b)(iv)(bb), 3 April 2017 to 17 September 2018.
    shared = region == "NORTHERN_IRELAND" and year == 2017
    for result in results:
        assert bool(result(CONDITION)) == shared
    if shared:
        assert results[0]() == pytest.approx(6000 - 0.65 * (11572.60 - 9061), abs=0.01)
    assert results[0]() == max(results[1](), results[2]())


@pytest.mark.parametrize(
    "region, year, premium",
    [
        ("LONDON", 2015, 45.95),
        ("LONDON", 2016, 45.95),
        ("LONDON", 2017, 46.40),
        ("NORTHERN_IRELAND", 2016, 45.95),
    ],
)
def test_the_disabled_partner_has_to_work(region, year, premium):
    result = couple(
        region,
        year,
        {"is_disabled_for_benefits": True, "private_pension_income": 3000},
        {},
    )
    # Sch 4 para 17(2)(b)(iv)(bb): £20 for the premium, no £17.10.
    allowance = 114.85 + premium
    taper = 0.65 * (3000 + 7800 - (20 + allowance) * 52)
    assert result("housing_benefit") == pytest.approx(6000 - taper, abs=0.01)
    assert not result(CONDITION)


@pytest.mark.parametrize("region", ["LONDON", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("esa_phase", ["assessment", "support"])
def test_until_2017_the_applicable_amount_decides_as_well(region, esa_phase):
    support = esa_phase == "support"
    award = {
        "esa_contrib_reported": 5701.80 if support else 3801.20,
        "esa_includes_support_component": support,
        "is_housing_benefit_claimant": True,
    }
    facts = (region, 2016, award, {"is_disabled_for_benefits": True}, {LCW: True})
    # Sch 3 para 13(9) rules out the premium, so only a component meets
    # para 17(2)(b)(iv)(aa).
    assert bool(couple(*facts)(CONDITION)) == support


@pytest.mark.parametrize("year", [2015, 2016])
def test_the_component_outlasts_an_award_that_the_time_limit_ended(year):
    main_phase = {"housing_benefit_has_main_phase_esa": True}
    disabled = {"is_disabled_for_benefits": True}
    # Sch 3 paras 21(2), 21A and 13(9): £29.05 and no premium. Then para
    # 17(2)(b)(iv): £20 + £17.10 for the disabled partner at 16 hours.
    taper = 0.65 * (3000 + 7800 - (37.10 + 114.85 + 29.05) * 52)
    for named in ({}, {"is_housing_benefit_claimant": True}):
        first = {"private_pension_income": 3000, **named}
        result = couple("LONDON", year, first, disabled, main_phase)
        assert result("housing_benefit") == pytest.approx(6000 - taper, abs=0.01)
    # Nobody disabled works here: £20 for the component alone.
    first = {"private_pension_income": 3000}
    result = couple("LONDON", year, first, {}, main_phase)
    assert result("housing_benefit") == pytest.approx(
        6000 - 0.65 * (3000 + 7800 - (20 + 114.85 + 29.05) * 52), abs=0.01
    )


def single(year, pension, rent=6000, bedrooms=1, family=None, **facts):
    """Housing Benefit of somebody of 45 who lives alone."""

    def dated(values):
        return {k: {year: v} for k, v in values.items()}

    person = {
        "age": 45,
        "private_pension_income": pension,
        "housing_benefit_reported": 1,
        **facts,
    }
    home = {
        "region": "LONDON",
        "tenure_type": "RENT_FROM_COUNCIL",
        "num_bedrooms": bedrooms,
        "rent": rent,
    }
    family = {"would_claim_uc": False, **(family or {})}
    simulation = Simulation(
        situation={
            "people": {"claimant": dated(person)},
            "benunits": {"family": {"members": ["claimant"], **dated(family)}},
            "households": {"home": {"members": ["claimant"], **dated(home)}},
        }
    )
    return float(simulation.calculate("housing_benefit", year)[0])


MAIN_PHASE = {"housing_benefit_has_main_phase_esa": True}


def test_a_single_claimant_keeps_the_component_after_the_time_limit():
    award = single(
        2016, 7280, family=MAIN_PHASE, is_disabled_for_benefits=True, pip_m=1133.60
    )
    taper = 0.65 * (7280 - (73.10 + 29.05) * 52)
    assert award == pytest.approx(6000 - taper, abs=0.01)


@pytest.mark.parametrize(
    "pension, rent, bedrooms, expected",
    [
        # Reg B13(3): 14% less for one spare room, 25% for two. Sch 3 paras 15,
        # 24 and 26: (92.05 + 48.50 + 21.20) x 52 = 8,411.00.
        (3120, 10400, 2, 8944 - 0.65 * (7308.60 + 3120 - 8411)),
        (3120, 6000, 3, 4500 - 0.65 * (7308.60 + 3120 - 8411)),
        # Income a penny below, at and a penny above the applicable amount.
        (1102.39, 10400, 2, 8944),
        (1102.40, 10400, 2, 8944),
        (1102.41, 10400, 2, 8943.99),
    ],
)
def test_a_spare_room_beside_the_support_component(pension, rent, bedrooms, expected):
    award = single(2025, pension, rent, bedrooms, esa_contrib_reported=7308.60)
    assert award == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize("pay", [780, 1040])
def test_a_spare_room_beside_pay_that_is_disregarded_in_full(pay):
    # Sch 4 para 3: £20 a week. The permitted-work amount could add nothing.
    award = single(
        2025, 3120, 10400, 2, esa_contrib_reported=7308.60, employment_income=pay
    )
    assert award == pytest.approx(7632.56, abs=0.01)


def test_a_spare_room_beside_the_full_allowance_under_25():
    # Sch 3 paras 1(1)(a) and 1A: 92.05 x 52 = 4,786.60, the same as the award.
    award = single(
        2025,
        3000,
        bedrooms=2,
        age=22,
        esa_contrib_use_assessed_award=True,
        esa_contrib_assessed_conditions_met=True,
        esa_contrib_assessed_work_related_group_weeks=52,
    )
    assert award == pytest.approx(5160 - 0.65 * 3000, abs=0.01)


@pytest.mark.parametrize("claimant, premium", [("first", 0), ("worker", 60.60)])
def test_the_named_claimants_credits_rule_the_premium_out(claimant, premium):
    # Sch 3 paras 12(b)(ii) and 13(9): the bar is on the claimant alone.
    name = {"is_housing_benefit_claimant": True}
    first = {"receives_limited_capability_for_work_credits": True}
    worker = {"pip_m": 1492.40}
    if claimant == "first":
        first.update(name)
    else:
        worker.update(name)
    result = couple("LONDON", 2024, first, worker)
    amount = result("housing_benefit_applicable_amount")
    assert amount == pytest.approx((142.25 + premium) * 52, abs=0.01)


def test_a_spare_room_beside_the_work_related_component():
    # Sch 3 paras 23 and 25: (73.10 + 29.05) x 52. Reg B13(3): 14% of £6,000.
    award = single(2016, 7280, bedrooms=2, family=MAIN_PHASE)
    taper = 0.65 * (7280 - (73.10 + 29.05) * 52)
    assert award == pytest.approx(5160 - taper, abs=0.01)


@pytest.mark.parametrize("pension", [8000, 8411, 9000])
def test_the_support_component_outlasts_the_award(pension):
    # Sch 3 paras 13(9), 15(1)(a), 21(2) and 24: £8,411.00 without an award in
    # payment.
    award = single(
        2025,
        pension,
        family=MAIN_PHASE,
        is_disabled_for_benefits=True,
        esa_includes_support_component=True,
    )
    assert award == pytest.approx(6000 - 0.65 * max(0, pension - 8411), abs=0.01)


@pytest.mark.parametrize("named", [False, True])
def test_the_claimants_award_ended_beside_a_partners(named):
    # Sch 3 paras 21 and 22(2): (114.85 + 29.05) x 52.
    first = {"is_housing_benefit_claimant": True} if named else {}
    partner = {"esa_contrib_reported": 3801.20, "esa_includes_support_component": False}
    result = couple("LONDON", 2016, first, partner, MAIN_PHASE)
    amount = result("housing_benefit_applicable_amount")
    assert amount == pytest.approx(7482.80, abs=0.01)


@pytest.mark.parametrize("limited", [None, True])
def test_two_people_in_the_assessment_phase_have_no_premium(limited):
    award = {"esa_contrib_reported": 3801.20, "esa_includes_support_component": False}
    family = {} if limited is None else {LCW: limited}
    result = couple("LONDON", 2016, award, {**award, "pip_m": 1133.60}, family)
    assert not result(CONDITION)


def test_two_people_with_credits_only_have_no_premium():
    credits = {"receives_limited_capability_for_work_credits": True}
    result = couple("LONDON", 2016, credits, {**credits, "pip_m": 1133.60})
    assert not result(CONDITION)


def couple(region, year, first, worker, family=None):
    """A couple without children, the second working 16 hours for £7,800."""

    def dated(values):
        return {k: {year: v} for k, v in values.items()}

    home = {
        "region": region,
        "tenure_type": "RENT_FROM_COUNCIL",
        "num_bedrooms": 1,
        "rent": 6000,
    }
    family = {"is_married": True, "would_claim_uc": False, **(family or {})}
    first = {"age": 45, "housing_benefit_reported": 1, **first}
    worker = {"age": 44, "hours_worked": 832, "employment_income": 7800, **worker}
    simulation = Simulation(
        situation={
            "people": {"first": dated(first), "worker": dated(worker)},
            "benunits": {"family": {"members": ["first", "worker"], **dated(family)}},
            "households": {"home": {"members": ["first", "worker"], **dated(home)}},
        }
    )
    return lambda name: float(simulation.calculate(name, year)[0])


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
