"""Weekly arithmetic for SI 1979/597, SI 1987/1967 and SI 2017/725."""

import pytest

from policyengine_uk import Simulation


def couple(year, facts, **family):
    def inputs(values):
        return {key: {year: value} for key, value in values.items()}

    country = family.pop("country", "ENGLAND")
    return Simulation(
        situation={
            "people": {"a": inputs({"age": 35, **facts}), "b": inputs({"age": 37})},
            "benunits": {"family": {"members": ["a", "b"], **inputs(family)}},
            "households": {
                "home": {"members": ["a", "b"], **inputs({"country": country})}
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
