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


@pytest.mark.parametrize("limit, disregarded", [(None, 1_040), (30, 1_560), (0, 0)])
def test_a_family_shares_one_limit_which_a_reform_can_change(limit, disregarded):
    """Two partners in 2024-25 with £1,000 of each payment: four disregards of
    £10 x 52 = £520 come to £2,080, and the family's limit is £20 x 52 = £1,040.
    In either order. A second family in the home has its own limit."""
    path = "gov.dwp.income_support.means_test.shared_income_disregard_limit"
    pensions = {"afcs": {2024: 1_000}, "war_widows_pension": {2024: 1_000}}
    adult = {"age": {2024: 35}, "is_claimant_or_partner": {2024: True}}
    people = {
        "first": {**adult, **pensions},
        "second": {**adult, **pensions},
        "lodger": {**adult, "afcs": {2024: 1_000}},
    }
    fixed = {
        "income_support_eligible": {2024: True},
        "income_support_applicable_amount": {2024: 6_000},
    }
    for couple in (["first", "second"], ["second", "first"]):
        simulation = Simulation(
            situation={
                "people": people,
                "benunits": {
                    "couple": {"members": couple, **fixed},
                    "lodger": {"members": ["lodger"], **fixed},
                },
                "households": {"home": {"members": [*couple, "lodger"]}},
            },
            reform=None if limit is None else {path: {"2024": limit}},
        )
        # £4,000 of pensions less the disregard; the lodger's £520, or £0.
        assert simulation.calculate("income_support_entitlement", 2024).tolist() == [
            6_000 - (4_000 - disregarded),
            6_000 - (1_000 - min(520, disregarded)),
        ]


@pytest.mark.parametrize("source", ["iidb", "afcs", "war_widows_pension"])
def test_a_negative_benefit_takes_nothing_off_other_income(source):
    """£6,000 - £3,000 of maintenance = £3,000, as on main. A negative Severe
    Disablement or Maternity Allowance pays out a carer benefit as well, on main
    too, until #3434 is merged, so they aren't here."""
    simulation = Simulation(
        situation={
            "people": {
                "claimant": {
                    "age": {2024: 35},
                    "is_claimant_or_partner": {2024: True},
                    "spousal_maintenance_income": {2024: 3_000},
                    source: {2024: -1_000},
                }
            },
            "benunits": {
                "family": {
                    "members": ["claimant"],
                    "income_support_eligible": {2024: True},
                    "income_support_applicable_amount": {2024: 6_000},
                }
            },
            "households": {"home": {"members": ["claimant"]}},
        }
    )
    assert simulation.calculate("income_support_entitlement", 2024)[0] == 3_000
