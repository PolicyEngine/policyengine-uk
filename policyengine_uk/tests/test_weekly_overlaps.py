"""Weekly arithmetic for SI 1979/597, SI 1987/1967 and SI 2017/725."""

import pytest

from policyengine_uk import Simulation


def couple(year, facts, partner=None, children=0, **family):
    def inputs(values):
        return {key: {year: value} for key, value in values.items()}

    country = family.pop("country", "ENGLAND")
    people = {
        "a": inputs({"age": 35, **facts}),
        "b": inputs({"age": 37, **(partner or {})}),
        **{f"child_{age}": inputs({"age": age}) for age in range(children)},
    }
    members = list(people)
    return Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": members, **inputs(family)}},
            "households": {
                "home": {"members": members, **inputs({"country": country})}
            },
        }
    )


@pytest.mark.parametrize("year", range(2015, 2027))
@pytest.mark.parametrize("weeks", [0, 1, 10, 26, 39, 52])
def test_weekly_overlap(year, weeks):
    # £150 displaces at most £100 of either weekly award.
    sim = couple(
        year,
        dict(
            carers_allowance_pre_overlap=5200,
            maternity_allowance=150 * weeks,
            maternity_allowance_weeks=weeks,
            statutory_paternity_pay=150 * weeks,
            statutory_paternity_pay_weeks=weeks,
        ),
        income_support_applicable_amount=5200,
        income_support_applicable_income=150 * weeks,
        income_support_counts_untaxed_benefits=False,
        income_support_eligible=True,
    )
    remaining = 100 * (52 - weeks)
    assert sim.calculate("carers_allowance", year)[0] == pytest.approx(
        remaining, abs=0.01
    )
    assert sim.calculate("income_support_entitlement", year)[0] == pytest.approx(
        remaining, abs=0.01
    )


@pytest.mark.parametrize("country", ["ENGLAND", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("excess", [-1, 0, 1, 7319, 7320, 7321])
def test_loan_limit(country, excess):
    # £200,000 at 3.66%. No waiting period remains.
    sim = couple(
        2025,
        {"income_support_reported": 1},
        country=country,
        would_claim_IS=True,
        would_claim_uc=False,
        legacy_benefits_closed=False,
        income_support_eligible=True,
        income_support_applicable_amount=7000,
        income_support_applicable_income=7000 + excess,
        support_for_mortgage_interest_loan_capital=200000,
    )
    assert sim.calculate("support_for_mortgage_interest_loan", 2025)[
        0
    ] == pytest.approx(max(0, 7320 - max(0, excess)), abs=0.01)


@pytest.mark.parametrize(
    "country, expected", [("WALES", 0), ("NORTHERN_IRELAND", 5200)]
)
def test_pension_preserves_underlying_entitlement(country, expected):
    sim = couple(
        2024,
        dict(
            incapacity_benefit_reported=5200,
            incapacity_benefit_long_term=1,
            war_widows_pension=6000,
        ),
        country=country,
    )
    assert sim.calculate("incapacity_benefit", 2024)[0] == pytest.approx(
        expected, abs=0.01
    )
    assert sim.calculate("income_support_qualifying_disability", 2024)[0]


@pytest.mark.parametrize("weeks", [10, 26, 39])
def test_maternity_allowance_beside_a_carer_award_for_part_of_the_year(weeks):
    """26 x £83.30, less £30 in the weeks of both."""
    sim = couple(
        2025,
        dict(
            carers_allowance_pre_overlap=26 * 83.30,
            maternity_allowance_reported=30 * weeks,
            maternity_allowance_weeks=weeks,
        ),
        would_claim_IS=False,
    )
    assert sim.calculate("carers_allowance", 2025)[0] == pytest.approx(
        26 * 83.30 - 30 * min(weeks, 26), abs=0.01
    )


@pytest.mark.parametrize("weeks, pension", [(26, 0), (52, 7800)])
def test_a_carer_award_at_a_published_rate_near_the_projected_one(weeks, pension):
    """At £89.50 a week either payment uses up every week of the award."""
    maternity_weeks = min(weeks, 39)
    sim = couple(
        2027,
        dict(
            carers_allowance_pre_overlap=89.50 * weeks,
            maternity_allowance_reported=130 * maternity_weeks
            if pension
            else 89.50 * weeks,
            maternity_allowance_weeks=maternity_weeks,
            war_widows_pension_reported=pension,
            war_widows_pension_weeks=52,
        ),
        would_claim_IS=False,
        would_claim_uc=False,
    )
    assert sim.calculate("carers_allowance", 2027)[0] == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize("children", [0, 2])
def test_two_parents_paid_for_different_numbers_of_weeks(children):
    """26 x £144.65 without pay, 13 x £24.65 with one payment, nothing with two."""
    sim = couple(
        2025,
        dict(statutory_maternity_pay=3120, statutory_maternity_pay_weeks=26),
        partner=dict(statutory_maternity_pay=1560, statutory_maternity_pay_weeks=13),
        children=children,
        income_support_applicable_amount=144.65 * 52,
        income_support_applicable_income=4680,
        income_support_counts_untaxed_benefits=False,
        income_support_eligible=True,
    )
    assert sim.calculate("income_support_entitlement", 2025)[0] == pytest.approx(
        4081.35, abs=0.01
    )


@pytest.mark.parametrize("weeks, free", [(26, 0), (20, 12), (30, 0)])
def test_one_parents_payments_follow_one_another(weeks, free):
    """£120 a week is above £92.05 in every week with either payment."""
    sim = couple(
        2025,
        dict(
            maternity_allowance=120 * weeks,
            maternity_allowance_weeks=weeks,
            statutory_maternity_pay=120 * weeks,
            statutory_maternity_pay_weeks=weeks,
        ),
        children=2,
        income_support_applicable_amount=92.05 * 52,
        income_support_applicable_income=240 * weeks,
        income_support_counts_untaxed_benefits=True,
        income_support_eligible=True,
    )
    assert sim.calculate("income_support_entitlement", 2025)[0] == pytest.approx(
        92.05 * free, abs=0.01
    )


@pytest.mark.parametrize("year", [2014, 2025])
def test_an_entered_award_counts_as_received(year):
    sim = couple(
        year,
        dict(
            statutory_maternity_pay=5265,
            statutory_maternity_pay_weeks=39,
            income_support_reported=1040,
        ),
        income_support=950.30,
    )
    assert sim.calculate("is_on_income_support", year).tolist() == [True, False]
