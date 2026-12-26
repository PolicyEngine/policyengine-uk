"""Income Support (General) Regulations 1987 reg 40 and Sch 9 para 16."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "benefit, disregard",
    [
        ("iidb", 0),
        ("sda", 0),
        ("maternity_allowance", 0),
        ("afcs", 520),
        ("war_widows_pension", 520),
        ("widowed_parents_allowance", 520),
        # Other taxable benefits already included in social_security_income.
        ("state_pension", 0),
        ("incapacity_benefit", 0),
        ("jsa_contrib", 0),
        ("esa_contrib_reported", 0),
        ("carers_allowance", 0),
        ("carer_support_payment", 0),
        ("scottish_carer_supplement", 0),
    ],
)
def test_income_support_counts_each_pound_once(benefit, disregard):
    # Hold eligibility and premiums fixed to isolate the income test.
    # £10 x 52 = £520. Check the last exempt and first counted pound.
    amounts = [519, 520, 521] if disregard else [0, 1]
    people, families, homes = {}, {}, {}
    for amount in amounts:
        name = f"person_{amount}"
        people[name] = {
            "age": {2024: 35},
            "is_claimant_or_partner": {2024: True},
            benefit: {2024: amount},
        }
        families[name] = {
            "members": [name],
            "income_support_eligible": {2024: True},
            "income_support_applicable_amount": {2024: 4706},
        }
        homes[name] = {"members": [name]}
    simulation = Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )
    expected = [4706 - max(0, amount - disregard) for amount in amounts]
    assert simulation.calculate("income_support_entitlement", 2024).tolist() == expected


def test_income_support_family_disregard_limit_can_be_reformed():
    simulation = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {2024: 40},
                    "is_claimant_or_partner": {2024: True},
                    "afcs": {2024: 1_000},
                    "war_widows_pension": {2024: 1_000},
                }
            },
            "benunits": {"family": {"members": ["adult"]}},
            "households": {"home": {"members": ["adult"]}},
        },
        reform={
            "gov.dwp.income_support.means_test.family_disregard_limit": {"2024": 15}
        },
    )
    # Two £10 weekly disregards limited to £15 for the family.
    assert simulation.calculate("income_support_applicable_income", 2024).item() == (
        2_000 - 15 * 52
    )


def test_supplementary_war_pension_is_exempt_before_weekly_disregard():
    simulation = Simulation(
        situation={
            "people": {
                "carer": {
                    "age": {2024: 35},
                    "care_hours": {2024: 35},
                    "would_claim_carers_allowance": {2024: False},
                    "income_support_reported": {2024: 4706},
                    # Service Pensions Order 2006 Sch 2 Part II Tables 5 and 7.
                    "war_widows_pension": {2024: (42.69 + 119.23) * 52},
                    "war_widows_supplementary_pension": {2024: 119.23 * 52},
                }
            },
            "benunits": {
                "family": {
                    "members": ["carer"],
                    "would_claim_IS": {2024: True},
                    "would_claim_uc": {2024: False},
                }
            },
            "households": {"home": {"members": ["carer"]}},
        }
    )
    # Sch 9 paras 54 and 16 leave (£42.69 - £10) x 52.
    assert simulation.calculate(
        "income_support_applicable_income", 2024
    ).item() == pytest.approx(1699.88)
    assert simulation.calculate("income_support", 2024).item() == pytest.approx(3006.12)
