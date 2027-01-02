"""Working-age HB, SI 2006/213 reg B13 and Schedules 3 and 4."""

import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def benefit(
    *,
    year=2024,
    rent=7000,
    rooms=1,
    partner=None,
    answer=None,
    region="LONDON",
    continuing=True,
    **facts,
):
    def dated(values):
        return {key: {year: value} for key, value in values.items()}

    claimant = dict(
        age=45,
        housing_benefit_reported=5200,
        is_housing_benefit_claimant=True,
        uc_limited_capability_for_work=True,
        uc_limited_capability_for_WRA=True,
        had_main_phase_esa_claim=continuing,
        receives_limited_capability_for_work_credits=continuing,
        pip_m=1492.40,
    )
    people = {"first": dated({**claimant, **facts})}
    if partner is not None:
        people["second"] = dated({"age": 40, **partner})
    family = dict(would_claim_uc=False, is_married=partner is not None)
    if answer is not None:
        family["housing_benefit_claimant_has_limited_capability_for_work"] = answer
    home = dict(
        tenure_type="RENT_FROM_COUNCIL", num_bedrooms=rooms, rent=rent, region=region
    )
    sim = Simulation(
        situation=dict(
            people=people,
            benunits={"family": {"members": list(people), **dated(family)}},
            households={"home": {"members": list(people), **dated(home)}},
        )
    )
    return sim.calculate("housing_benefit", year)[0]


@pytest.mark.parametrize(
    "year, decision, pay, expected",
    [
        # Sch 4 para 17(2)(b)(v): the partner who works needs the decision on
        # work-related activity. 7000 - .65 x (52 x 138.20 + 12500 - 52 x 20
        # - 52 x (142.25 + 29.75 + 47.70)).
        (2024, "uc_limited_capability_for_work", 12500, 2305.7000),
        # With that decision 52 x 17.10 more of the pay is left out.
        (2024, "uc_limited_capability_for_WRA", 12500, 2883.6800),
        # 7000 - .65 x (52 x 109.65 + 8000 - 1040 - 52 x (114.85 + 22.85 + 36.55)).
        (2017, "uc_limited_capability_for_work", 8000, 4659.4800),
    ],
)
def test_worker_needs_the_decision_on_work_related_activity(
    year, decision, pay, expected
):
    result = benefit(
        year=year,
        uc_limited_capability_for_work=False,
        uc_limited_capability_for_WRA=False,
        continuing=False,
        pip_m=0,
        esa_contrib_use_assessed_award=True,
        esa_contrib_assessed_conditions_met=True,
        esa_contrib_assessed_support_group_weeks=52,
        partner={"employment_income": pay, "weekly_hours": 20, decision: True},
    )
    assert result == pytest.approx(expected, abs=0.001)


def test_partner_pay():
    # Sch 4 paras 3 and 17. Only the claimant has the decision.
    # 7000 - .65 x (12500 - 52 x (20 + 142.25 + 29.75 + 47.70)).
    result = benefit(
        pip_m=0,
        pip_dl=5644.60,
        partner=dict(employment_income=12500, weekly_hours=20),
    )
    assert result == pytest.approx(6976.8600, abs=0.001)


@pytest.mark.parametrize(
    "year,pay,hours,rooms,rent,extra,expected",
    [
        # Rent after B13 less .65 x (pay - 52 x (159.05 + 20 + 17.10)).
        (2024, 10400, 16, 1, 7000, dict(is_disabled_for_benefits=True), 6869.8700),
        (
            2024,
            10400,
            16,
            1,
            7000,
            dict(region="SCOTLAND", pip_m=0, adp_mobility=1492.40),
            6869.8700,
        ),
        # In 2026 the applicable amount is 8730.80.
        (2026, 11000, 16, 1, 7000, dict(is_disabled_for_benefits=True), 6779.0000),
        # At 15 hours only £20. 7500 - .65 x (10400 - 52 x 179.05).
        (2024, 10400, 15, 3, 10000, {}, 6791.8900),
    ],
)
def test_single_pay(year, pay, hours, rooms, rent, extra, expected):
    result = benefit(
        year=year,
        employment_income=pay,
        weekly_hours=hours,
        rooms=rooms,
        rent=rent,
        **extra,
    )
    assert result == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "year,rent,pension,extra,expected",
    [
        # Reg B13 and Sch 3 para 22. 75% rent - .65 x (pensions - 11424.40).
        (2024, 10000, 7000, {}, 5825.8600),
        (2024, 10000, 7000, dict(region="SCOTLAND"), 5825.8600),
        (2024, 7000, 7000, {}, 3575.8600),
        (2024, 8000, 6500, dict(pip_m=0, is_blind=True), 4975.8600),
        # 7500 - .65 x (14000 - 12058.80).
        (2026, 10000, 7000, {}, 6238.2200),
        # Second claimant gets no enhanced premium. 7500 - .65 x (14000 - 9877.40).
        (2024, 10000, 7000, dict(second=True), 4820.3100),
    ],
)
def test_credited_partner(year, rent, pension, extra, expected):
    result = benefit(
        year=year,
        rent=rent,
        rooms=3,
        private_pension_income=pension,
        is_housing_benefit_claimant=False,
        partner=dict(
            private_pension_income=pension,
            receives_limited_capability_for_work_credits=True,
            is_housing_benefit_claimant=extra.get("second", False),
        ),
        **{key: value for key, value in extra.items() if key != "second"},
    )
    assert result == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "year,extra,expected",
    [
        # 6020 - .65 x (12000 - 520 - 8944 or 9440.60).
        (2024, dict(partner=dict(employment_income=12000, weekly_hours=20)), 4371.6000),
        (2026, dict(partner=dict(employment_income=12000, weekly_hours=20)), 4694.3900),
        # 6020 - .65 x (10400 - 260 - 5790.20).
        (2024, dict(employment_income=10400, weekly_hours=10), 3192.6300),
        # 7500 - .65 x (12000 - 52 x (159.05 + 20 + 17.10)).
        (
            2024,
            dict(
                employment_income=12000,
                weekly_hours=20,
                continuing=True,
                rooms=3,
                rent=10000,
            ),
            6329.8700,
        ),
    ],
)
def test_family_answer_and_pay(year, extra, expected):
    facts = {"rooms": 2, "continuing": False, **extra}
    assert benefit(year=year, answer=True, **facts) == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("year", [2015, 2016])
def test_continuing_work_group(year):
    # Sch 3 paras 21–23 and Sch 4 para 3. NI is .12 x (10000 - 8060).
    # 10000 - .65 x (9767.20 - 52 x (73.10 + 29.05 + 20)).
    result = benefit(
        year=year,
        rent=10000,
        pip_m=1133.60,
        uc_limited_capability_for_WRA=False,
        employment_income=10000,
        weekly_hours=15,
    )
    assert result == pytest.approx(7779.9900, abs=0.001)


@pytest.mark.parametrize(
    "year, facts, expected",
    [
        # Sch 3 paras 1A(a) and 21(2). 7800 - .65 x (9620 - 52 x weekly), with
        # 73.10 + 36.20 + 15.75, 90.50 + 47.70 + 20.85 and 73.10 + 29.05.
        (2015, {}, 5773.6900),
        (2024, {}, 6922.8900),
        (2024, dict(region="SCOTLAND"), 6922.8900),
        (2015, dict(uc_limited_capability_for_WRA=False), 4999.6700),
        (2024, dict(age=25), 6922.8900),
        # No earlier claim: 71.70 + 20.85.
        (2024, dict(continuing=False), 4675.1900),
    ],
)
def test_full_allowance_under_25_with_a_component(year, facts, expected):
    result = benefit(
        year=year,
        rent=10400,
        rooms=3,
        **{
            "age": 24,
            "pip_m": 0,
            "is_blind": True,
            "private_pension_income": 9620,
            **facts,
        },
    )
    assert result == pytest.approx(expected, abs=0.001)


def test_work_group_with_disability_indicator():
    # Para 13(9) still excludes the ordinary premium. As above,
    # 10000 - .65 x (9767.20 - 52 x (73.10 + 29.05 + 20)).
    result = benefit(
        year=2016,
        rent=10000,
        pip_m=1133.60,
        is_disabled_for_benefits=True,
        uc_limited_capability_for_WRA=False,
        employment_income=10000,
        weekly_hours=15,
    )
    assert result == pytest.approx(7779.9900, abs=0.001)


def test_continuing_claimant_has_priority():
    # Para 22(2). 7000 - .65 x (9500 - 52 x (114.85 + 29.05)).
    result = benefit(
        year=2016,
        pip_m=0,
        private_pension_income=9500,
        uc_limited_capability_for_WRA=False,
        partner=dict(uc_limited_capability_for_WRA=True),
    )
    assert result == pytest.approx(5688.8200, abs=0.001)
