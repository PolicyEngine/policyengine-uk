"""Income Support (General) Regulations 1987 reg 40 and Sch 9 para 16."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "benefit, disregard",
    [
        ("iidb", 0),
        ("sda", 0),
        pytest.param("maternity_allowance", 0, id="maternity-flat-rate-weeks"),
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
        # Sch 9 paras 81 and 88 disregard the two Scottish supplements in full.
        ("carers_allowance_supplement", float("inf")),
        ("scottish_carer_supplement", float("inf")),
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
    if benefit == "maternity_allowance":
        # £1 covers 1/184.03 weeks of the £90.50 weekly award.
        expected = [4706, 4706 - 90.50 / 184.03]
        assert simulation.calculate(
            "income_support_entitlement", 2024
        ).tolist() == pytest.approx(expected, abs=0.01)
    else:
        assert (
            simulation.calculate("income_support_entitlement", 2024).tolist()
            == expected
        )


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
    "country, disabled",
    [
        ("WALES", False),
        ("SCOTLAND", True),
        ("NORTHERN_IRELAND", False),
    ],
)
def test_partner_sda_gives_one_disability_premium(country, disabled):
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
    # The partner's own award counts (Sch 2 para 12(1)(a)(i); in Northern Ireland
    # SR 1987/459 Sch 2 para 12), once.
    shared = simulation.calculate("working_age_benefits_premiums", 2024).item()
    assert shared == pytest.approx(60.60 * 52)
    assert simulation.calculate(
        "income_support_applicable_amount", 2024
    ).item() == pytest.approx((142.25 + 60.60) * 52)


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


@pytest.mark.parametrize(
    "year, other_age, payments, expected",
    [
        # Retain the basic couple allowance until pensioner premiums exist. The
        # claimant's own award gives the disability premium of £61.65. By law
        # it's the pensioner premium of £201.95 less the award: £12,043.20.
        (2025, 70, {"sda": 5980}, (144.65 + 61.65) * 52),
        (2024, 70, {"afcs": 2444}, 142.25 * 52),
        (2024, 65, {"afcs": 2444}, (142.25 - 37) * 52),
        (2024, 66, {"afcs": 2444}, 142.25 * 52),
        # Schedule 2 paras 11-12 and 15. DLA is itself exempt.
        (2024, 3, {"dla_m": 1495, "iidb": 2303.60}, 6916 - 2303.60),
        (2024, 3, {"dla_m": 0, "iidb": 2303.60}, 4706 - 2303.60),
        # Reg 38(11). A loss cannot offset wages or the newly counted SDA.
        *[
            (
                2024,
                3,
                {
                    "self_employment_income": profit,
                    "employment_income": 1560,
                    "sda": 2100,
                },
                6916 - 2100 - 520 - max(0, profit),
            )
            for profit in (-200, 0, 1)
        ],
        # Schedule 8 para 4 and Schedule 9 para 16 operate independently.
        *[
            (
                2025,
                0,
                {
                    "is_disabled_for_benefits": True,
                    "employment_income": pay,
                    "afcs": 1300,
                },
                (92.05 + 43.20 - 15) * 52 - max(0, pay - 1040),
            )
            for pay in (1039, 1040, 1041)
        ],
        (2024, 3, {"afcs": 1040, "afcs_guaranteed_income_payment": 520}, 4706),
        (2024, 3, {"afcs": 1041, "afcs_guaranteed_income_payment": 520}, 4705),
        # Service Pensions Order 2006 Sch 1, mobility supplement £84.55.
        (
            2024,
            3,
            {"afcs": (94 + 84.55) * 52, "war_pension_mobility_supplement": 84.55 * 52},
            (90.50 + 42.50 - 94 + 10) * 52,
        ),
        (
            2024,
            3,
            {
                "war_widows_pension": 161.92 * 52,
                "war_widows_supplementary_pension": 119.23 * 52,
            },
            3006.12,
        ),
        # Regs 29, 31 and 32. £184.03 exhausts the award only in paid weeks.
        (
            2024,
            3,
            {"maternity_allowance": 184.03 * 20, "maternity_allowance_weeks": 20},
            90.50 * 32,
        ),
        (
            2024,
            3,
            {"maternity_allowance": 90 * 20, "maternity_allowance_weeks": 20},
            4706 - 1800,
        ),
        (
            2024,
            3,
            {"maternity_allowance": 184.03 * 52, "maternity_allowance_weeks": 52},
            0,
        ),
    ],
)
def test_income_support_payment_details(year, other_age, payments, expected):
    adult = {
        "age": 60 if other_age >= 65 else 35,
        "care_hours": 0 if other_age == 3 else 35,
        "would_claim_carers_allowance": False,
        "income_support_reported": 4706,
        **payments,
    }
    people = {"adult": {key: {year: value} for key, value in adult.items()}}
    if other_age:
        people["other"] = {"age": {year: other_age}}
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": list(people),
                    "would_claim_IS": {year: True},
                    "would_claim_uc": {year: False},
                    "would_claim_pc": {year: False},
                }
            },
            "households": {"home": {"members": list(people)}},
        }
    )
    assert simulation.calculate("income_support", year).item() == pytest.approx(
        expected, abs=0.01
    )


def test_maternity_allowance_spells_are_person_specific():
    # £142.25 for 32 weeks, £92.25 for ten, then zero for the last ten.
    people = {
        name: {
            "age": {2024: 35},
            "maternity_allowance": {2024: weeks * rate},
            "maternity_allowance_weeks": {2024: weeks},
        }
        for name, weeks, rate in [("first", 20, 50), ("second", 10, 184.03)]
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": list(people),
                    "income_support_eligible": {2024: True},
                }
            },
            "households": {"home": {"members": list(people)}},
        }
    )
    assert simulation.calculate(
        "income_support_entitlement", 2024
    ).item() == pytest.approx(142.25 * 32 + 92.25 * 10)
