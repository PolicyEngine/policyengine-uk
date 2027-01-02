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
        # Sch 2 paras 5 and 15: pensioner replaces disability. Reg 40 counts SDA.
        (2025, 70, {"sda": 5980}, (144.65 + 201.95) * 52 - 5980),
        # Sch 9 para 16: £47 weekly less £10 disregarded, including at age 66.
        (2024, 70, {"afcs": 2444}, (142.25 + 190.70 - 37) * 52),
        (2024, 65, {"afcs": 2444}, (142.25 - 37) * 52),
        (2024, 66, {"afcs": 2444}, (142.25 + 190.70 - 37) * 52),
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


NI = "NORTHERN_IRELAND"
IIDB = 2303.60  # £44.30 x 52, an award of 20 per cent in 2024-25.
CHILD = {"age": 3}


def lone(**facts):
    return {"age": 35, "income_support_reported": 100, **facts}


def carer(age=48, **facts):
    return {"age": age, "care_hours": 40, "income_support_reported": 100, **facts}


def income_support(families, region=NI, year=2024, capital=None):
    """The award of each family in one home. A family is its adults and its
    children."""
    people, units = {}, {}
    for i, (adults, children) in enumerate(families):
        names = []
        for j, facts in enumerate([*adults, *children]):
            names.append(f"person_{i}_{j}")
            people[names[-1]] = {
                "is_claimant_or_partner": {year: j < len(adults)},
                **{key: {year: value} for key, value in facts.items()},
            }
        units[f"family_{i}"] = {
            "members": names,
            "would_claim_IS": {year: True},
            "would_claim_uc": {year: False},
            "would_claim_pc": {year: False},
        }
        if capital is not None:
            units[f"family_{i}"]["income_support_assessable_capital"] = {year: capital}
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": units,
            "households": {"home": {"members": list(people), "region": {year: region}}},
        }
    )
    return simulation.calculate("income_support", year).tolist()


# Weekly amounts in 2024-25: £90.50 for one adult, £142.25 for a couple, carer
# premium £45.60, Carer's Allowance £81.90, disability premium £42.50 or £60.60,
# SDA £113.10. A carer alone has £54.20 and a couple with a carer £105.95.
@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize(
    "adults, children, expected",
    [
        ([lone(iidb_reported=IIDB)], [CHILD], (90.50 - 44.30) * 52),
        ([lone(sda_reported=1)], [CHILD], (90.50 + 42.50 - 113.10) * 52),
        (
            [carer(51), {"age": 53, "sda_reported": 1}],
            [],
            (105.95 + 60.60 - 113.10) * 52,
        ),
        (
            [carer(iidb_reported=IIDB), {"age": 50, "iidb_reported": IIDB}],
            [],
            (105.95 - 2 * 44.30) * 52,
        ),
        ([carer(50, iidb_reported=1151.80)], [], 54.20 * 52 - 1151.80),
        # The award ends at £90.50 x 52 = £4,706.
        ([lone(iidb_reported=4705.99)], [CHILD], 0.01),
        ([lone(iidb_reported=4706)], [CHILD], 0),
        ([lone(iidb_reported=4706.01)], [CHILD], 0),
        # Maternity Allowance of £90 ends the award in its own 20 weeks.
        (
            [
                lone(
                    iidb_reported=IIDB,
                    maternity_allowance_reported=1800,
                    maternity_allowance_weeks=20,
                )
            ],
            [CHILD],
            (90.50 - 44.30) * 32,
        ),
        # Reg 38(11): a loss takes nothing off the payment.
        (
            [lone(iidb_reported=IIDB, self_employment_income=-520)],
            [CHILD],
            (90.50 - 44.30) * 52,
        ),
        # The disability premium doesn't depend on limited capability for work.
        (
            [
                lone(
                    iidb_reported=IIDB,
                    pip_m=28.70 * 52,
                    receives_limited_capability_for_work_credits=True,
                )
            ],
            [CHILD],
            (90.50 + 42.50 - 44.30) * 52,
        ),
        # Without either payment, or with one to a child only, nothing counts.
        ([lone()], [CHILD], 4706),
        ([lone(iidb_reported=0, sda_reported=0)], [CHILD], 4706),
        ([lone(iidb_reported=-100)], [CHILD], 4706),
        ([lone()], [{**CHILD, "iidb_reported": 500}], 4706),
        ([lone(afcs_reported=2444)], [CHILD], 4706),
        # Maternity Allowance of £90 leaves 50p a week for its 20 weeks.
        (
            [lone(maternity_allowance_reported=1800, maternity_allowance_weeks=20)],
            [CHILD],
            90.50 * 32 + 0.50 * 20,
        ),
        # A carer without either payment keeps £5 a week of pay.
        ([carer(50, employment_income=1040)], [], 54.20 * 52 - (1040 - 5 * 52)),
        # £5,881.20 of Widowed Parent's Allowance leaves no SDA to count.
        (
            [lone(sda_reported=1, widowed_parents_allowance=5881.20)],
            [CHILD],
            6916 - 5361.20,
        ),
        # Mixed-age couples keep the earlier test: £190.70 a week with neither
        # payment, and no premium with one.
        ([carer(), {"age": 70}], [], (105.95 + 190.70) * 52),
        ([carer(), {"age": 70, "iidb_reported": IIDB}], [], 105.95 * 52),
    ],
)
def test_northern_ireland_counts_sda_and_iidb(adults, children, expected):
    # SR 1987/459 reg 40 counts income in full unless Sch 9 lists it.
    assert income_support([(adults, children)]) == pytest.approx([expected], abs=0.001)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize(
    "pay, partner_pay, expected",
    [
        # One carer: £20 x 52 = £1,040 is ignored (Sch 8 para 6A).
        (1039.99, None, 54.20 * 52 - 1151.80),
        (1040, None, 54.20 * 52 - 1151.80),
        (1040.01, None, 54.20 * 52 - 1151.80 - 0.01),
        # A couple share the £20. A partner's pay alone has £10 (para 6).
        (1040, 0, 105.95 * 52 - IIDB),
        (1040, 1040, 105.95 * 52 - IIDB - 1040),
        (0, 520, 105.95 * 52 - IIDB),
        (0, 520.01, 105.95 * 52 - IIDB - 0.01),
    ],
)
def test_northern_ireland_carers_keep_their_pay(pay, partner_pay, expected):
    if partner_pay is None:
        adults = [carer(50, employment_income=pay, iidb_reported=1151.80)]
    else:
        adults = [
            carer(employment_income=pay, iidb_reported=IIDB),
            {"age": 50, "employment_income": partner_pay},
        ]
    assert income_support([(adults, [])]) == pytest.approx([expected], abs=0.001)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_northern_ireland_disabled_family_keeps_its_pay():
    # Sch 8 para 4: SDA brings the disability premium and £20 a week.
    adults = [carer(employment_income=1040), {"age": 53, "sda_reported": 1}]
    assert income_support([(adults, [])]) == pytest.approx(
        [(105.95 + 60.60 - 113.10) * 52], abs=0.001
    )


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize(
    "capital, expected",
    [(6000, 2402.40), (6000.01, 2350.40), (16000, 322.40), (16000.01, 0)],
)
def test_northern_ireland_savings_beside_iidb(capital, expected):
    # £1 a week for each £250 or part of it above £6,000, nothing above £16,000.
    family = ([lone(iidb_reported=IIDB)], [CHILD])
    assert income_support([family], capital=capital) == pytest.approx(
        [expected], abs=0.001
    )


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize(
    "term, expected",
    [
        ({"incapacity_benefit_long_term": 1}, (90.50 + 42.50 - 44.30) * 52 - 2000),
        ({"incapacity_benefit_long_term": 0}, (90.50 - 44.30) * 52 - 2000),
        # Without the term the earlier test stays.
        ({}, 4706 - 2000),
        # SDA brings the premium whatever the term is.
        ({"sda": 1000, "iidb_reported": 0}, 6916 - 2000 - 1000),
    ],
)
def test_northern_ireland_iidb_beside_incapacity_benefit(term, expected):
    parent = lone(
        **{"incapacity_benefit_reported": 2000, "iidb_reported": IIDB, **term}
    )
    assert income_support([([parent], [CHILD])]) == pytest.approx([expected], abs=0.001)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize(
    "age, born, older_claims, expected",
    [
        # 66 on 6 October: a mixed-age couple. 66 by 5 April: the premium of
        # the remaining weeks would be missing. Both keep £105.95 x 52.
        (66, 19581006, False, 5509.40),
        (65, 19581007, False, 5509.40),
        (65, 19581106, False, 5509.40),
        (65, 19590405, False, 5509.40),
        # 66 in the next year.
        (65, 19590406, False, 5509.40 - IIDB),
        # The claimant reaches the age, so there is no premium to miss.
        (65, 19581106, True, 5509.40 - IIDB),
    ],
)
def test_northern_ireland_partner_near_pension_age(age, born, older_claims, expected):
    older = {"age": age, "date_of_birth": born, "iidb_reported": IIDB}
    younger = carer()
    if older_claims:
        older.update(income_support_reported=100, care_hours=40)
        younger = {"age": 48}
    assert income_support([([younger, older], [])]) == pytest.approx(
        [expected], abs=0.001
    )


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize(
    "year, adults, children, expected",
    [
        (2015, [lone(iidb_reported=1747.20)], [CHILD], 73.10 * 52 - 1747.20),
        (2019, [lone(iidb_reported=1861.60)], [CHILD], 73.10 * 52 - 1861.60),
        # A partner of 65 reaches the age on 6 November 2019.
        (
            2019,
            [carer(), {"age": 65, "iidb_reported": 1861.60}],
            [],
            (114.85 + 36.85 - 66.15) * 52,
        ),
        # SDA of £115 replaces Carer's Allowance.
        (
            2025,
            [carer(51, sda_reported=1), {"age": 53, "sda_reported": 1}],
            [],
            (144.65 + 46.40 + 61.65 - 2 * 115) * 52,
        ),
        # Income Support has ended.
        (2026, [lone(iidb_reported=IIDB)], [CHILD], 0),
    ],
)
def test_northern_ireland_counts_sda_and_iidb_in_each_year(
    year, adults, children, expected
):
    assert income_support([(adults, children)], year=year) == pytest.approx(
        [expected], abs=0.001
    )


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize(
    "adults, children, expected",
    [
        (
            [
                lone(
                    iidb_reported=IIDB,
                    pip_m=28.70 * 52,
                    receives_limited_capability_for_work_credits=True,
                )
            ],
            [CHILD],
            (90.50 + 42.50 - 44.30) * 52,
        ),
        # A mixed-age couple: £10 a week of the Armed Forces payment is ignored.
        (
            [carer(), {"age": 70, "afcs_reported": 2444}],
            [],
            (105.95 + 190.70) * 52 - (2444 - 10 * 52),
        ),
    ],
)
def test_great_britain_keeps_its_means_test(adults, children, expected):
    award = income_support([(adults, children)], region="LONDON")
    assert award == pytest.approx([expected], abs=0.001)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("region", [NI, "LONDON"])
def test_iidb_counts_for_its_own_family_only(region):
    families = [([lone(iidb_reported=IIDB)], [CHILD]), ([lone()], [CHILD])]
    assert income_support(families, region=region) == pytest.approx(
        [(90.50 - 44.30) * 52, 4706], abs=0.001
    )
