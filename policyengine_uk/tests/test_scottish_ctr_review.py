from datetime import date

import pytest
from policyengine_core import periods

from policyengine_uk import Simulation


def glasgow(
    period, *, age=35, partner_age=None, child=None, savings=0, uc=False, **applicant
):
    calendar_year = period.start.year
    periods_to_supply = {str(period), str(calendar_year)}

    def by_period(value):
        return dict.fromkeys(periods_to_supply, value)

    people = {
        "applicant": {
            name: by_period(value) for name, value in {"age": age, **applicant}.items()
        }
    }
    if partner_age is not None:
        people["partner"] = {"age": by_period(partner_age)}
    if child is not None:
        people["child"] = {
            name: by_period(value) for name, value in {"age": 10, **child}.items()
        }
    return Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": list(people),
                    "would_claim_uc": by_period(uc),
                    "would_claim_pc": by_period(False),
                }
            },
            "households": {
                "home": {
                    "members": list(people),
                    "country": by_period("SCOTLAND"),
                    "local_authority": by_period("GLASGOW_CITY"),
                    "savings": by_period(savings),
                }
            },
        }
    )


def annual_snapshot(date):
    return periods.period(date[:4])


def set_review_input(simulation, name, period, value):
    # The reviewed revision has no holder for these facts. Its calculated
    # result must still be compared with the statutory amount.
    if name in simulation.tax_benefit_system.variables:
        simulation.set_input(
            name, period, value if isinstance(value, list) else [value]
        )


def set_assessment_date(simulation, period, on_date):
    set_review_input(
        simulation,
        "council_tax_reduction_scottish_assessment_date",
        period,
        date.fromisoformat(on_date),
    )


def set_2013_claim_inputs(simulation, period, *, universal_credit):
    # Supply the established route and passporting facts for the 2013 claim.
    for name, value in {
        "council_tax_reduction_head_applies_alone": False,
        "council_tax_reduction_pensioner": False,
        "council_tax_reduction_universal_credit_award": universal_credit,
        "council_tax_reduction_relevant_income_based_benefit": False,
        "in_receipt_of_guarantee_credit": False,
        "in_receipt_of_savings_credit_only": False,
    }.items():
        simulation.set_input(name, period, [value])


@pytest.mark.parametrize(
    ("protection", "has_child", "expected"),
    [
        ("STANDARD", True, 6763.64),
        ("HIGHER_LONE_PARENT", True, 6866.60),
        ("NONE", True, 5712.20),
        ("STANDARD", False, 0),
    ],
)
def test_working_age_protected_family_premium(protection, has_child, expected):
    period = annual_snapshot("2026-04-01")
    simulation = glasgow(period, child={} if has_child else None)
    set_review_input(
        simulation,
        "council_tax_reduction_scottish_family_premium_protection",
        period,
        protection,
    )
    amount = simulation.calculate(
        "council_tax_reduction_working_age_child_amounts", period
    )[0]
    assert amount == pytest.approx(expected)


@pytest.mark.parametrize(
    ("on_date", "expected"), [("2026-11-05", 19.48), ("2026-11-06", 20.22)]
)
@pytest.mark.parametrize("protected", [False, True])
def test_pension_age_protected_family_premium(on_date, expected, protected):
    period = annual_snapshot(on_date)
    simulation = glasgow(period, age=70, child={})
    set_assessment_date(simulation, period, on_date)
    set_review_input(
        simulation,
        "council_tax_reduction_scottish_family_premium_protection",
        period,
        "STANDARD" if protected else "NONE",
    )
    amount = simulation.calculate(
        "council_tax_reduction_pensioner_family_premium", period
    )[0]
    assert amount / 52 == pytest.approx(expected if protected else 0)


@pytest.mark.parametrize(
    ("on_date", "expected"),
    [("2022-04-01", 9417.72), ("2022-06-19", 9417.72), ("2022-06-20", 9566.96)],
)
def test_2022_disabled_child_premiums_follow_the_operative_paragraph(on_date, expected):
    period = annual_snapshot(on_date)
    simulation = glasgow(period, child={"dla_sc": 4804.80})
    set_assessment_date(simulation, period, on_date)
    amount = simulation.calculate(
        "council_tax_reduction_working_age_child_amounts", period
    )[0]
    assert amount == pytest.approx(expected)


def test_blind_child_with_higher_uc_addition_gets_both_premiums():
    period = annual_snapshot("2026-04-01")
    simulation = glasgow(period, child={"is_blind": True}, uc=True)
    assert (
        simulation.calculate("uc_individual_severely_disabled_child_element", period)[1]
        > 0
    )
    amount = simulation.calculate(
        "council_tax_reduction_working_age_child_amounts", period
    )[0]
    assert amount == pytest.approx(11871.60)


@pytest.mark.parametrize(
    ("applicant", "uc"),
    [
        ({"uc_limited_capability_for_WRA": True}, True),
        ({"pip_dl": 5959.20}, False),
    ],
    ids=["lcwra", "enhanced-pip"],
)
def test_adult_enhanced_disability_premium_condition(applicant, uc):
    period = annual_snapshot("2026-04-01")
    simulation = glasgow(period, uc=uc, **applicant)
    condition = simulation.calculate(
        "meets_council_tax_reduction_enhanced_disability_premium_condition", period
    )[0]
    assert condition
    premiums = simulation.calculate(
        "council_tax_reduction_working_age_adult_premiums", period
    )[0]
    expected = 22 if uc else 22 + 86.05
    assert premiums / 52 == pytest.approx(expected)


def test_2013_annual_capital_uses_uc_assessment():
    period = periods.period("2013")
    simulation = glasgow(period, uc=True, savings=20000)
    set_2013_claim_inputs(simulation, period, universal_credit=True)
    simulation.set_input("uc_assessable_capital", period, [15000])
    assert (
        simulation.calculate("council_tax_reduction_assessable_capital", period)[0]
        == 15000
    )


@pytest.mark.parametrize(
    ("on_date", "age", "partner_age", "expected"),
    [
        ("2013-09-30", 60, None, 0),
        ("2013-10-01", 60, None, 1),
        ("2013-09-30", 59, None, 1),
        ("2013-09-30", 59, 60, 0),
    ],
)
def test_2013_working_age_tariff_threshold(on_date, age, partner_age, expected):
    period = annual_snapshot(on_date)
    simulation = glasgow(period, age=age, partner_age=partner_age, savings=6001)
    set_assessment_date(simulation, period, on_date)
    set_2013_claim_inputs(simulation, period, universal_credit=False)
    simulation.set_input("uc_assessable_capital", period, [0])
    assert not simulation.calculate("council_tax_reduction_pensioner", period)[0]
    assert (
        simulation.calculate("council_tax_reduction_tariff_income", period)[0] / 52
        == expected
    )


@pytest.mark.parametrize(
    ("on_date", "expected"),
    [(None, 17.45), ("2016-04-30", 17.45), ("2016-05-01", 0)],
)
def test_2016_ordinary_pension_age_family_premium(on_date, expected):
    period = periods.period("2016")
    simulation = glasgow(period, age=70, child={})
    if on_date:
        set_assessment_date(simulation, period, on_date)
    amount = simulation.calculate(
        "council_tax_reduction_pensioner_family_premium", period
    )[0]
    assert amount / 52 == pytest.approx(expected)


@pytest.mark.parametrize(
    ("status", "weeks", "expected"),
    [
        ("CDP_HIGHEST", 0, True),
        ("ADP_ENHANCED", 0, True),
        ("PADP", 0, True),
        ("SADLA_HIGHEST", 0, True),
        ("DLA_HIGHEST_SUSPENDED", 0, True),
        ("PIP_ENHANCED_SUSPENDED", 0, True),
        ("AA_HOSPITAL", 52, True),
        ("AA_HOSPITAL", 52.125, False),
    ],
)
def test_adult_enhanced_disability_premium_additional_awards(status, weeks, expected):
    period = periods.period("2026")
    simulation = glasgow(period)
    set_review_input(
        simulation,
        "council_tax_reduction_scottish_enhanced_disability_award",
        period,
        status,
    )
    set_review_input(
        simulation,
        "council_tax_reduction_scottish_inpatient_weeks",
        period,
        weeks,
    )
    assert (
        bool(
            simulation.calculate(
                "meets_council_tax_reduction_enhanced_disability_premium_condition",
                period,
            )[0]
        )
        == expected
    )


@pytest.mark.parametrize(("partner_weeks", "expected"), [(0, True), (53, False)])
def test_adult_enhanced_disability_inpatient_couple(partner_weeks, expected):
    period = periods.period("2026")
    simulation = glasgow(period, partner_age=36)
    set_review_input(
        simulation,
        "council_tax_reduction_scottish_enhanced_disability_award",
        period,
        ["ADP_ENHANCED", "NONE"],
    )
    set_review_input(
        simulation,
        "council_tax_reduction_scottish_inpatient_weeks",
        period,
        [53, partner_weeks],
    )
    condition = simulation.calculate(
        "meets_council_tax_reduction_enhanced_disability_premium_condition", period
    )
    assert condition.tolist() == [expected, False]


@pytest.mark.parametrize("support_component", [False, True])
def test_esa_support_component_qualifies_applicant_without_uc(support_component):
    period = periods.period("2026")
    simulation = glasgow(
        period,
        esa_contrib_reported=5000,
        esa_includes_support_component=support_component,
    )
    condition = simulation.calculate(
        "meets_council_tax_reduction_enhanced_disability_premium_condition", period
    )[0]
    assert bool(condition) == support_component


@pytest.mark.parametrize(
    ("on_date", "status", "expected"),
    [
        ("2024-10-20", "PADP", False),
        ("2024-10-21", "PADP", True),
        ("2024-10-30", "AA_HOSPITAL", False),
        ("2024-10-31", "AA_HOSPITAL", True),
        ("2024-10-31", "PADP_HOSPITAL", True),
    ],
)
def test_pension_age_disability_and_hospital_protection_dates(
    on_date, status, expected
):
    period = annual_snapshot(on_date)
    simulation = glasgow(period)
    set_assessment_date(simulation, period, on_date)
    set_review_input(
        simulation,
        "council_tax_reduction_scottish_enhanced_disability_award",
        period,
        status,
    )
    condition = simulation.calculate(
        "meets_council_tax_reduction_enhanced_disability_premium_condition", period
    )[0]
    assert bool(condition) == expected
