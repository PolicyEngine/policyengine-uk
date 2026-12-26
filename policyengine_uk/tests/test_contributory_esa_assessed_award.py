"""Contributory Employment and Support Allowance worked out from entered facts.

Welfare Reform Act 2007 s. 2 and the Employment and Support Allowance
Regulations 2013 (SI 2013/379) regs. 62 (rates) and 67 (half of a pension above
£85 a week). The annual examples use the post-22 June rule for 2017-18.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

# Year: main rate, under 25 in the assessment phase, support component and
# work-related activity component.
RATES = {
    2015: (73.10, 57.90, 36.20, 29.05),
    2016: (73.10, 57.90, 36.20, 29.05),
    2017: (73.10, 57.90, 36.20, 0),
    2018: (73.10, 57.90, 37.65, 0),
    2019: (73.10, 57.90, 38.55, 0),
    2020: (74.35, 58.90, 39.20, 0),
    2021: (74.70, 59.20, 39.40, 0),
    2022: (77.00, 61.05, 40.60, 0),
    2023: (84.80, 67.20, 44.70, 0),
    2024: (90.50, 71.70, 47.70, 0),
    2025: (92.05, 72.90, 48.50, 0),
    2026: (95.55, 75.65, 50.35, 0),
}
NATIONS = ("ENGLAND", "WALES", "SCOTLAND")


def simulate(year, homes, family_inputs={}, home_inputs={}, **options):
    """Each home is (nation, [families]). The inputs apply to every family and
    every home."""
    situation = {"people": {}, "benunits": {}, "households": {}}
    for h, (nation, families) in enumerate(homes):
        members = []
        for f, family in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(family))]
            for name, person in zip(names, family):
                situation["people"][name] = {
                    variable: value if isinstance(value, dict) else {year: value}
                    for variable, value in person.items()
                }
            situation["benunits"][f"b{h}_{f}"] = {
                "members": names,
                **{
                    variable: {year: value} for variable, value in family_inputs.items()
                },
            }
            members += names
        situation["households"][f"h{h}"] = {
            "members": members,
            "country": {year: nation},
            **{variable: {year: value} for variable, value in home_inputs.items()},
        }
    return Simulation(situation=situation, **options)


def claimant(support=0, work_related=0, assessment=0, pension=0, age=50, **inputs):
    return {
        "age": age,
        "esa_contrib_use_assessed_award": True,
        "esa_contrib_assessed_conditions_met": True,
        "esa_contrib_assessed_support_group_weeks": support,
        "esa_contrib_assessed_work_related_group_weeks": work_related,
        "esa_contrib_assessed_assessment_phase_weeks": assessment,
        "esa_contrib_assessed_weekly_pension": pension,
        **inputs,
    }


def award(year, *people, nation="ENGLAND", **options):
    """Each person's award, each living alone."""
    homes = [(nation, [[person]]) for person in people]
    return simulate(year, homes, **options).calculate("esa_contrib", year).tolist()


def test_support_group_with_a_pension_in_each_nation():
    homes = [
        (nation, [[claimant(52, pension=105, private_pension_income=105 * 52)]])
        for nation in NATIONS
    ]
    # £92.05 + £48.50 - (£105 - £85) / 2 = £130.55 a week.
    assert simulate(2025, homes).calculate("esa_contrib", 2025).tolist() == (
        pytest.approx([6_788.60] * 3, abs=0.01)
    )


@pytest.mark.parametrize("year", list(RATES))
def test_rates_of_each_group(year):
    main, young, support, work_related = RATES[year]
    awards = award(
        year,
        claimant(support=52),
        claimant(work_related=52),
        claimant(assessment=13),
        # In 2017 put the work-related weeks on or after 23 June.
        claimant(assessment=13, age=24),
        claimant(assessment=13, age=25),
        claimant(support=10, work_related=5, assessment=13, age=20),
    )
    assert awards == pytest.approx(
        [
            52 * (main + support),
            52 * (main + work_related),
            13 * main,
            13 * young,
            13 * main,
            10 * (main + support) + 5 * (main + work_related) + 13 * young,
        ],
        abs=0.01,
    )


def test_pension_at_and_around_the_limits():
    awards = award(
        2025,
        *[
            claimant(work_related=1, pension=pension)
            # £85 takes nothing off. A penny more would take off half a penny,
            # which is left out. £86.01 takes off 50p, not 50.5p. £269.10 takes
            # off all £92.05, and more can't make the award negative.
            for pension in (-100, 0, 85, 85.01, 85.02, 86.01, 269.10, 1_000)
        ],
    )
    assert awards == pytest.approx(
        [92.05, 92.05, 92.05, 92.05, 92.04, 91.55, 0, 0], abs=0.001
    )


def test_weeks_are_whole_years_at_most():
    awards = award(
        2025,
        claimant(support=60),
        claimant(support=40, work_related=40, assessment=40),
        claimant(support=-5),
        claimant(),
        claimant(support=52, esa_contrib_assessed_conditions_met=False),
    )
    assert awards == pytest.approx(
        [52 * 140.55, 40 * 140.55 + 12 * 92.05, 0, 0, 0], abs=0.01
    )


def test_reported_award_is_the_default_and_never_added():
    awards = award(
        2025,
        {"age": 50, "esa_contrib_reported": 4_000},
        claimant(support=10, esa_contrib_reported=4_000),
        # Facts without the switch change nothing.
        claimant(support=10, esa_contrib_use_assessed_award=False),
    )
    assert awards == pytest.approx([4_000, 1_405.50, 0], abs=0.01)


def test_income_tax_and_universal_credit_count_the_award():
    pay = 20_000
    homes = [
        ("ENGLAND", [[claimant(support=52, employment_income=pay)]]),
        ("ENGLAND", [[{"age": 50, "employment_income": pay}]]),
    ]
    simulation = simulate(2025, homes)
    tax = simulation.calculate("income_tax", 2025)
    # £140.55 x 52 = £7,308.60, taxed at 20%.
    assert tax[0] - tax[1] == pytest.approx(1_461.72, abs=0.02)
    assert simulation.calculate("uc_unearned_income", 2025).tolist() == pytest.approx(
        [7_308.60, 0], abs=0.02
    )


def test_a_worked_out_award_acts_as_the_same_reported_one():
    amount = 52 * 140.55
    results = []
    for person in (
        claimant(support=52),
        # Universal Credit knows the group of a worked-out award only.
        {
            "age": 50,
            "esa_contrib_reported": amount,
            "uc_limited_capability_for_WRA": True,
        },
    ):
        partner = {"age": 45, "employment_income": 9_000}
        lodger = {"age": 30, "employment_income": 15_000}
        simulation = simulate(2025, [("ENGLAND", [[person, partner], [lodger]])])
        results.append(
            [
                simulation.calculate(variable, 2025).tolist()
                for variable in (
                    "income_tax",
                    "universal_credit",
                    "carers_allowance",
                    "household_net_income",
                )
            ]
        )
    for worked_out, reported in zip(*results):
        np.testing.assert_allclose(worked_out, reported, atol=0.05)


def test_weeks_are_paid_only_in_their_own_year():
    simulation = simulate(2025, [("ENGLAND", [[claimant(support=30)]])])
    assert simulation.calculate("esa_contrib", 2025)[0] == pytest.approx(
        30 * 140.55, abs=0.01
    )
    assert simulation.calculate("esa_contrib", 2026)[0] == 0


def test_a_neighbour_who_uses_it_changes_nothing_else():
    home = ("ENGLAND", [[{"age": 50, "esa_contrib_reported": 4_000}]])
    alone = simulate(2025, [home])
    together = simulate(2025, [home, ("WALES", [[claimant(support=52)]])])
    for variable in ("esa", "income_tax", "universal_credit", "household_net_income"):
        assert (
            together.calculate(variable, 2025)[0] == alone.calculate(variable, 2025)[0]
        )


def test_a_reform_of_the_support_component():
    reform = {"gov.dwp.ESA.contrib.support_component": {"2025": 60}}
    assert award(2025, claimant(support=52), reform=reform) == pytest.approx(
        [52 * 152.05], abs=0.01
    )


COUNCIL_TENANT = {"rent": 12_000, "tenure_type": "RENT_FROM_COUNCIL"}


def test_known_annual_cap_exemption_for_one_support_week():
    sim = simulate(
        2025,
        [("ENGLAND", [[claimant(1)]])],
        home_inputs={**COUNCIL_TENANT, "region": "LONDON", "rent": 24_000},
    )
    # UC regs 36, 80A and 83. The annual model lifts the cap all year
    # and gives no LCWRA element. One exempt month would give about £18,236.
    annual = 24_000 + 12 * 400.14 - 140.55
    assert sim.calculate("universal_credit", 2025).tolist() == pytest.approx(
        [annual], abs=0.01
    )


def test_known_under_25_gap_before_23_june_2017():
    # Unprotected claim, 10 April to 18 June after eight weeks of extended
    # sickness on JSA (reg 5(4)(b)). SI 2017/581 reg 8 was not yet in force.
    statutory = 10 * 57.90
    [annual_model] = award(2017, claimant(age=24, assessment=5, work_related=5))
    assert annual_model - statutory == pytest.approx(5 * (73.10 - 57.90), abs=0.01)


@pytest.mark.parametrize(
    "inputs, monthly, uc",
    [
        ({}, 429.80, 14_669.60),
        ({"uc_receives_new_claimant_health_element": True}, 217.26, 12_119.12),
    ],
)
def test_support_group_health_rates_2026(inputs, monthly, uc):
    # UC reg 36. Rent + 12 × (standard allowance £424.90 + health) less ESA.
    sim = simulate(
        2026,
        [("ENGLAND", [[claimant(52)]])],
        family_inputs=inputs,
        home_inputs=COUNCIL_TENANT,
    )
    for name, expected in [
        ("esa_contrib", 7_586.80),
        ("uc_LCWRA_element", monthly * 12),
        ("universal_credit", uc),
    ]:
        assert sim.calculate(name, 2026).tolist() == pytest.approx([expected], abs=0.01)


def test_pension_for_esa_and_annual_pension_for_uc():
    homes = [
        ("ENGLAND", [[claimant(52, pension=105, private_pension_income=annual)]])
        for annual in (0, 105 * 52)
    ]
    sim = simulate(2025, homes, home_inputs=COUNCIL_TENANT)
    # UC regs 36, 66 and 67. The pension and ESA both count as income.
    maximum = 12_000 + 12 * (400.14 + 423.27)
    assert sim.calculate("esa_contrib", 2025).tolist() == pytest.approx(
        [6_788.60] * 2, abs=0.01
    )
    assert sim.calculate("universal_credit", 2025).tolist() == pytest.approx(
        [maximum - 6_788.60, 9_632.32], abs=0.01
    )


@pytest.mark.parametrize("year, eldest", [(2025, 26.05), (2026, 27.05)])
def test_young_person_award_weeks(year, eldest):
    parent = {"age": 50, "is_parent": True}
    student = {"age": 18, "current_education": "POST_SECONDARY"}
    homes = [
        ("ENGLAND", [[parent, claimant(work_related=w, **student)]])
        for w in (1, 51, 52)
    ]
    homes.append(("ENGLAND", [[parent, {**student, "esa_contrib_reported": 100}]]))
    sim = simulate(year, homes)
    # SI 2006/223 reg 8 and SI 2006/965 reg 2. A report has no duration.
    assert sim.calculate("child_benefit", year).tolist() == pytest.approx(
        [51 * eldest, eldest, 0, 0], abs=0.01
    )


@pytest.mark.parametrize(
    "amount, annual",
    [
        ("uc_child_element", 339 * 12),
        ("child_minimum_guarantee_addition", 78.10 * 52),
    ],
)
def test_young_person_child_additions(amount, annual):
    homes = [
        (
            "ENGLAND",
            [
                [
                    {
                        "age": 70 if amount.startswith("child") else 50,
                        "is_parent": True,
                    },
                    claimant(
                        work_related=w, age=18, current_education="POST_SECONDARY"
                    ),
                ]
            ],
        )
        for w in (1, 51, 52)
    ]
    sim = simulate(2025, homes)
    assert sim.calculate(amount, 2025).tolist() == pytest.approx(
        [annual * 51 / 52, annual / 52, 0], abs=0.01
    )


def test_younger_child_gets_first_rate_during_older_siblings_award():
    family = [
        {"age": 50, "is_parent": True},
        claimant(work_related=13, age=18, current_education="POST_SECONDARY"),
        {"age": 12},
    ]
    sim = simulate(2025, [("ENGLAND", [family])])
    assert sim.calculate("child_benefit", 2025).tolist() == pytest.approx(
        [52 * 26.05 + 39 * 17.25], abs=0.01
    )


def test_unsuccessful_claim_preserves_scottish_heating_payment():
    sim = simulate(
        2025,
        [("SCOTLAND", [[claimant(esa_contrib_assessed_conditions_met=False)]])],
        family_inputs={"esa_income": 5_000, "would_claim_uc": False},
    )
    assert sim.calculate("esa_includes_support_component", 2025).tolist() == [True]
    # SSI 2023/16 regs 4 and 9.
    assert sim.calculate("winter_heating_payment", 2025).tolist() == [59.75]


IN_HOSPITAL = "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay"


def with_pension(pension, **facts):
    return claimant(pension=pension, private_pension_income=52 * pension, **facts)


def test_a_pension_that_ends_the_payment_leaves_the_hospital_premium_out():
    # In 2025-26 £140.55 a week is gone at a pension of 85 + 2 x 140.55 =
    # £366.10. Limited capability for work rules the disability premium out on
    # both sides (SI 2006/213 Sch 3 para 13(9)).
    homes = [
        (
            "SCOTLAND",
            [
                [
                    with_pension(
                        pension,
                        age=55,
                        housing_benefit_reported=1,
                        **{IN_HOSPITAL: True},
                        **facts,
                    )
                ]
            ],
        )
        for pension, facts in (
            (366, {"support": 52}),
            (367, {"support": 52}),
            # No award, so nothing says that they have limited capability.
            (367, {}),
        )
    ]
    simulation = simulate(
        2025,
        homes,
        # An award that has not moved to Universal Credit.
        family_inputs={"would_claim_uc": False},
        home_inputs=COUNCIL_TENANT,
    )

    def result(variable):
        return simulation.calculate(variable, 2025).tolist()

    assert result("esa_contrib") == pytest.approx([2.60, 0, 0], abs=0.01)
    assert result("has_own_esa_award") == [True, True, False]
    assert result("housing_benefit_hospital_disability_premium") == pytest.approx(
        [0, 0, 2_246.40], abs=0.01
    )
    assert result("council_tax_reduction_working_age_adult_premiums") == (
        pytest.approx([0, 0, 2_246.40], abs=0.01)
    )
    assert result("housing_benefit") == pytest.approx(
        [3_560.82, 3_535.13, 4_995.29], abs=0.02
    )


def test_a_nil_award_rules_income_support_out():
    # The claimant must not be entitled to the allowance (SSCBA 1992 s.
    # 124(1)(h)), whether or not a pension leaves any of it payable.
    homes = [
        (
            "ENGLAND",
            [
                [
                    with_pension(
                        pension,
                        work_related=weeks,
                        income_support_reported=100,
                        is_carer_for_benefits=True,
                    )
                ]
            ],
        )
        for pension, weeks in ((269, 52), (270, 52), (270, 0))
    ]
    simulation = simulate(2025, homes)
    assert simulation.calculate("esa_contrib", 2025).tolist() == pytest.approx(
        [2.60, 0, 0], abs=0.01
    )
    assert simulation.calculate("income_support_eligible", 2025).tolist() == [
        False,
        False,
        True,
    ]


def test_a_nil_award_still_says_which_group_the_person_is_in():
    # £92.05 a week is gone at a pension of 85 + 2 x 92.05 = £269.10.
    simulation = simulate(
        2025,
        [
            (
                "ENGLAND",
                [[with_pension(pension, **group, is_disabled_for_benefits=True)]],
            )
            for group in ({"work_related": 52}, {"support": 52})
            for pension in (269, 400)
        ],
    )
    assert simulation.calculate("esa_contrib", 2025).tolist() == pytest.approx(
        [2.60, 0, 52 * 48.55, 0], abs=0.01
    )
    for variable, expected in (
        ("esa_includes_support_component", [False, False, True, True]),
        ("uc_limited_capability_for_WRA", [False, False, True, True]),
        ("uc_limited_capability_for_work", [True] * 4),
    ):
        assert simulation.calculate(variable, 2025).tolist() == expected, variable


def test_universal_credit_has_the_lower_health_element_for_the_work_group():
    # 2015-16: £126.11 a month. The annual model gives a whole year's element,
    # or none, so the group must hold for at least half of the 52 weeks.
    homes = [
        ("SCOTLAND", [[claimant(age=35, **facts)]])
        for facts in (
            {"work_related": 39},
            {"work_related": 39, "is_disabled_for_benefits": True},
            {"work_related": 26},
            {"work_related": 25},
            {"work_related": 25, "support": 1},
            {"assessment": 52},
            {"work_related": 39, "esa_contrib_assessed_conditions_met": False},
        )
    ]
    simulation = simulate(2015, homes, home_inputs=COUNCIL_TENANT)
    element = 12 * 126.11
    assert simulation.calculate("uc_LCW_element", 2015).tolist() == pytest.approx(
        [element, element, element, 0, element, 0, 0], abs=0.01
    )
    # The award is 39 x (£73.10 + £29.05) = £3,983.85 and comes off in full.
    assert simulation.calculate("universal_credit", 2015).tolist()[:2] == (
        pytest.approx([13_343.31, 13_343.31], abs=0.02)
    )


def test_universal_credit_has_the_higher_health_element_for_the_support_group():
    # £423.27 a month in 2025-26.
    homes = [
        ("ENGLAND", [[claimant(age=35, **facts)]])
        for facts in (
            {"support": 52},
            {"support": 26},
            {"support": 25},
            {"support": 25, "work_related": 27},
        )
    ]
    simulation = simulate(2025, homes)
    element = 12 * 423.27
    assert simulation.calculate("uc_LCWRA_element", 2025).tolist() == pytest.approx(
        [element, element, 0, 0], abs=0.01
    )
    # At least 26 weeks in the two groups give limited capability for work.
    assert simulation.calculate("uc_limited_capability_for_work", 2025).tolist() == [
        True,
        True,
        False,
        True,
    ]


@pytest.mark.parametrize(
    "year, facts, override",
    [
        (2015, {"work_related": 39}, "uc_limited_capability_for_work"),
        (2025, {"support": 52}, "uc_limited_capability_for_WRA"),
        # A claimant still in the three-month wait for the element.
        (2025, {"support": 52}, "uc_LCWRA_element"),
    ],
)
def test_an_entered_answer_wins(year, facts, override):
    simulation = simulate(year, [("ENGLAND", [[claimant(**facts)]])])
    assert simulation.calculate("uc_disability_elements", year)[0] > 1_500
    simulation = simulate(year, [("ENGLAND", [[claimant(**facts)]])])
    simulation.set_input(override, year, np.array([0]))
    assert simulation.calculate("uc_disability_elements", year)[0] == 0


def test_last_years_support_group_does_not_carry_over():
    person = claimant(is_disabled_for_benefits=True)
    person["esa_contrib_assessed_support_group_weeks"] = {2025: 52}
    person["esa_contrib_assessed_work_related_group_weeks"] = {2025: 0, 2026: 52}
    simulation = simulate(2025, [("ENGLAND", [[person]])])
    for variable, expected in (
        ("esa_includes_support_component", [True, False]),
        ("uc_limited_capability_for_WRA", [True, False]),
        ("uc_limited_capability_for_work", [True, True]),
    ):
        results = [bool(simulation.calculate(variable, y)[0]) for y in (2025, 2026)]
        assert results == expected, variable


@pytest.mark.parametrize("year", [2019, 2025])
@pytest.mark.parametrize(
    "nation, condition",
    [
        ("ENGLAND", "extended_childcare_entitlement_work_condition"),
        ("ENGLAND", "tax_free_childcare_work_condition"),
        ("WALES", "wales_childcare_offer_parent_condition"),
    ],
)
def test_childcare_help_counts_a_nil_award(nation, condition, year):
    # One parent works. The other is entitled to the allowance, whether or not
    # a pension leaves any of it payable.
    child = {"age": 3}
    worker = {"age": 45, "employment_income": 30_000, "in_work": True}
    others = (
        with_pension(200, work_related=20),
        with_pension(400, work_related=20),
        with_pension(400),
    )
    simulation = simulate(
        year, [(nation, [[other, worker, child]]) for other in others]
    )
    award = simulation.calculate("esa_contrib", year)[::3]
    assert (award > 0).tolist() == [True, False, False]
    assert simulation.calculate(condition, year)[::3].tolist() == [True, True, False]
