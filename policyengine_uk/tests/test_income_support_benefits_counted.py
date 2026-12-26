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


@pytest.mark.parametrize("recipient", ["parent", "child"])
def test_sda_disability_premium_for_lone_parent(recipient):
    people = {
        "parent": {
            "age": {2024: 45},
            "is_parent": {2024: True},
            "income_support_reported": {2024: 4706},
        },
        "child": {"age": {2024: 3}},
    }
    people[recipient]["sda_reported"] = {2024: 1}
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": list(people),
                    "would_claim_IS": {2024: True},
                    "would_claim_uc": {2024: False},
                }
            },
            "households": {"home": {"members": list(people)}},
        }
    )
    # Schedule 2 paras 11, 12 and 15: (£90.50 + £42.50) x 52 less £5,881.20.
    adult = recipient == "parent"
    assert simulation.calculate("income_support_applicable_amount", 2024).item() == (
        6916 if adult else 4706
    )
    assert simulation.calculate("income_support", 2024).item() == pytest.approx(
        1034.80 if adult else 4706
    )


@pytest.mark.parametrize(
    "country, disabled, extra",
    [
        ("WALES", False, 60.60 * 52),
        ("SCOTLAND", True, 0),
        ("NORTHERN_IRELAND", False, 0),
    ],
)
def test_partner_sda_adds_only_missing_gb_disability_premium(country, disabled, extra):
    simulation = Simulation(
        situation={
            "people": {
                "claimant": {
                    "age": {2024: 40},
                    "is_disabled_for_benefits": {2024: disabled},
                },
                "partner": {"age": {2024: 42}, "sda": {2024: 1000}},
            },
            "benunits": {"family": {"members": ["claimant", "partner"]}},
            "households": {
                "home": {"members": ["claimant", "partner"], "country": {2024: country}}
            },
        }
    )
    shared = simulation.calculate("working_age_benefits_premiums", 2024).item()
    assert shared == pytest.approx(60.60 * 52 if disabled else 0)
    assert simulation.calculate(
        "income_support_applicable_amount", 2024
    ).item() == pytest.approx(142.25 * 52 + shared + extra)


UNTAXED_BENEFITS = ("iidb", "sda", "maternity_allowance", "afcs", "war_widows_pension")


@pytest.mark.parametrize(
    "negative",
    [(source,) for source in UNTAXED_BENEFITS]
    + [("widowed_parents_allowance",), UNTAXED_BENEFITS],
)
def test_negative_benefits_cannot_reduce_partner_income(negative):
    # Hold overlapping carer payments at zero to isolate regulation 40.
    people = {
        name: {
            "age": {2024: 40},
            "is_claimant_or_partner": {2024: True},
            "carers_allowance": {2024: 0},
            "carer_support_payment": {2024: 0},
            **{source: {2024: amount} for source in sources},
        }
        for name, sources, amount in [
            ("claimant", UNTAXED_BENEFITS + ("widowed_parents_allowance",), 1000),
            ("partner", negative, -100),
        ]
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"family": {"members": list(people)}},
            "households": {"home": {"members": list(people)}},
        }
    )
    # Six positive benefits, less three £520 disregards capped at £1,040.
    assert simulation.calculate("income_support_applicable_income", 2024).item() == 4960


def test_combined_afcs_has_one_disregard_per_adult():
    simulation = Simulation(
        situation={
            "people": {"adult": {"age": {2024: 35}, "afcs": {2024: 500 + 500}}},
            "benunits": {"family": {"members": ["adult"]}},
            "households": {"home": {"members": ["adult"]}},
        }
    )
    assert simulation.calculate("income_support_applicable_income", 2024).item() == 480
    parameter = simulation.tax_benefit_system.parameters.gov.dwp.income_support.means_test.widowed_parents_allowance_disregard
    assert "one disregard per adult" in parameter.description
