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
    # The saved support component (SI 2017/260 art 27). A claim that began in
    # the year has £36.20 (SI 2017/204 reg 3(4)).
    2017: (73.10, 57.90, 36.55, 0),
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
NO_UC = {"would_claim_uc": False}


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


def with_pension(pension, **facts):
    return claimant(pension=pension, private_pension_income=52 * pension, **facts)


def award(year, *people, nation="ENGLAND", **options):
    """Each person's award, each living alone without Universal Credit, which
    leaves a year with assessment weeks to the report."""
    homes = [(nation, [[person]]) for person in people]
    options = {"family_inputs": NO_UC, **options}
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
        # Compare the phase rates over complete years.
        claimant(assessment=52),
        claimant(assessment=52, age=24),
        claimant(assessment=52, age=25),
        claimant(support=39, assessment=13, age=20),
        claimant(work_related=39, assessment=13, age=20),
    )
    assert awards == pytest.approx(
        [
            52 * (main + support),
            52 * (main + work_related),
            52 * main,
            52 * young,
            52 * main,
            # Assessment weeks show a claim that began in the year.
            39 * (main + (36.20 if year == 2017 else support)) + 13 * young,
            39 * (main + work_related) + 13 * young,
        ],
        abs=0.01,
    )


def test_pension_at_and_around_the_limits():
    awards = award(
        2025,
        *[
            # Use a full year to isolate the pension deduction.
            claimant(work_related=52, pension=pension)
            # £85 takes nothing off. A penny more would take off half a penny,
            # which is left out. £86.01 takes off 50p, not 50.5p. £269.10 takes
            # off all £92.05, and more can't make the award negative.
            for pension in (-100, 0, 85, 85.01, 85.02, 86.01, 269.10, 1_000)
        ],
    )
    assert awards == pytest.approx([4786.60] * 4 + [4786.08, 4760.60, 0, 0], abs=0.01)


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
        # Three overlapping phases cannot describe a year.
        [52 * 140.55, 0, 0, 0, 0],
        abs=0.01,
    )


def test_reported_award_is_the_default_and_never_added():
    awards = award(
        2025,
        {"age": 50, "esa_contrib_reported": 4_000},
        # Only a full year replaces the report.
        claimant(support=52, esa_contrib_reported=4_000),
        # Facts without the switch change nothing.
        claimant(support=10, esa_contrib_use_assessed_award=False),
    )
    assert awards == pytest.approx([4_000, 7_308.60, 0], abs=0.01)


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


@pytest.mark.parametrize("switch", [False, True])
def test_partial_weeks_keep_main_in_both_years(switch):
    # Neither a short award nor carried weeks cover a year.
    person = claimant(support=30, esa_contrib_use_assessed_award=switch)
    simulation = simulate(2025, [("ENGLAND", [[person]])])
    for year in (2025, 2026):
        assert simulation.calculate("esa_contrib", year)[0] == 0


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


@pytest.mark.parametrize("switch", [False, True])
def test_one_week_keeps_main_london_cap(switch):
    # One week cannot exempt the whole year from the cap.
    person = claimant(1, esa_contrib_use_assessed_award=switch)
    sim = simulate(
        2025,
        [("ENGLAND", [[person]])],
        home_inputs={**COUNCIL_TENANT, "region": "LONDON", "rent": 24_000},
    )
    assert sim.calculate("universal_credit", 2025)[0] == pytest.approx(16967, abs=0.01)


@pytest.mark.parametrize("switch", [False, True])
def test_under_25_before_23_june_2017_keeps_main(switch):
    # Ten weeks do not establish the rate across the June transition.
    person = claimant(
        age=24, assessment=5, work_related=5, esa_contrib_use_assessed_award=switch
    )
    assert award(2017, person) == [0]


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
@pytest.mark.parametrize("switch", [False, True])
def test_partial_young_person_award_keeps_main(year, eldest, switch):
    # Only the full-year calculation or a positive report excludes the child.
    parent = {"age": 50, "is_parent": True}
    student = {"age": 18, "current_education": "POST_SECONDARY"}
    homes = [
        (
            "ENGLAND",
            [
                [
                    parent,
                    claimant(
                        work_related=w, esa_contrib_use_assessed_award=switch, **student
                    ),
                ]
            ],
        )
        for w in (1, 51, 52)
    ]
    homes.append(("ENGLAND", [[parent, {**student, "esa_contrib_reported": 100}]]))
    sim = simulate(year, homes)
    # SI 2006/223 reg 8 and SI 2006/965 reg 2. A report has no duration.
    assert sim.calculate("child_benefit", year).tolist() == pytest.approx(
        [52 * eldest, 52 * eldest, 0 if switch else 52 * eldest, 0], abs=0.01
    )


@pytest.mark.parametrize(
    "amount, annual",
    [
        ("uc_child_element", 339 * 12),
        ("child_minimum_guarantee_addition", 78.10 * 52),
    ],
)
@pytest.mark.parametrize("switch", [False, True])
def test_partial_year_keeps_main_child_additions(amount, annual, switch):
    # No child addition is prorated for an incomplete year.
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
                        work_related=w,
                        esa_contrib_use_assessed_award=switch,
                        age=18,
                        current_education="POST_SECONDARY",
                    ),
                ]
            ],
        )
        for w in (1, 51, 52)
    ]
    sim = simulate(2025, homes)
    assert sim.calculate(amount, 2025).tolist() == pytest.approx(
        [annual, annual, 0 if switch else annual], abs=0.01
    )


@pytest.mark.parametrize("switch", [False, True])
def test_younger_child_keeps_main_rate_for_partial_year(switch):
    # A short award cannot change sibling order.
    family = [
        {"age": 50, "is_parent": True},
        claimant(
            work_related=13,
            esa_contrib_use_assessed_award=switch,
            age=18,
            current_education="POST_SECONDARY",
        ),
        {"age": 12},
    ]
    sim = simulate(2025, [("ENGLAND", [family])])
    assert sim.calculate("child_benefit", 2025).tolist() == pytest.approx(
        [52 * 26.05 + 52 * 17.25], abs=0.01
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


def test_hospital_support_group_keeps_report_and_main_premiums():
    # In law the missing support component and enhanced premium replace the
    # disability premium (HB about £5,891 at £367 a week, SI 2006/213 Sch 3).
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

    assert result("esa_contrib") == pytest.approx([0, 0, 0], abs=0.01)
    assert result("has_own_esa_award") == [False, False, False]
    assert result("housing_benefit_hospital_disability_premium") == pytest.approx(
        [2_246.40] * 3, abs=0.01
    )
    assert result("council_tax_reduction_working_age_adult_premiums") == (
        pytest.approx([2_246.40] * 3, abs=0.01)
    )
    assert result("housing_benefit") == pytest.approx(
        [5_022.33, 4_995.29, 4_995.29], abs=0.01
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
    # Exercise the lower element with complete years in the work group. The two
    # with 13 assessment weeks used to have it for twelve months. By law it
    # starts in the fourth (SI 2013/376 reg 28, SI 2013/381 reg 35(9)(a)), so the
    # year is left to the reported award, here none.
    homes = [
        ("SCOTLAND", [[claimant(age=35, **facts)]])
        for facts in (
            {"work_related": 52},
            {"work_related": 52, "is_disabled_for_benefits": True},
            {"work_related": 39, "assessment": 13},
            {"work_related": 25},
            {"work_related": 40, "assessment": 13},
            {"assessment": 52},
            {
                "work_related": 39,
                "assessment": 13,
                "esa_contrib_assessed_conditions_met": False,
            },
        )
    ]
    simulation = simulate(2015, homes, home_inputs=COUNCIL_TENANT)
    element = 12 * 126.11
    assert simulation.calculate("uc_LCW_element", 2015).tolist() == pytest.approx(
        [element, element, 0, 0, 0, 0, 0], abs=0.01
    )
    # The award is 52 x (£73.10 + £29.05) = £5,311.80 and comes off in full.
    assert simulation.calculate("universal_credit", 2015).tolist()[:2] == (
        pytest.approx([12_015.36, 12_015.36], abs=0.01)
    )


def test_universal_credit_has_the_higher_health_element_for_the_support_group():
    # £423.27 a month in 2025-26.
    homes = [
        ("ENGLAND", [[claimant(age=35, **facts)]])
        for facts in (
            {"support": 52},
            # The report stands, with no element. This used to expect twelve
            # months, but the decision counts in Universal Credit only from the
            # fourth month (SI 2013/376 reg 28, SI 2013/381 reg 35(9)(a)).
            {"assessment": 13, "support": 39},
            {"support": 25},
            {"work_related": 52},
        )
    ]
    simulation = simulate(2025, homes)
    element = 12 * 423.27
    assert simulation.calculate("uc_LCWRA_element", 2025).tolist() == pytest.approx(
        [element, 0, 0, 0], abs=0.01
    )
    # Either main group establishes limited capability for work.
    assert simulation.calculate("uc_limited_capability_for_work", 2025).tolist() == [
        True,
        False,
        False,
        True,
    ]


@pytest.mark.parametrize(
    "year, facts, uc",
    [
        # £12,000 + 12 × £400.14 - £8,320. By law ESA of £4,728.10 comes off and
        # nine months of £423.27 go on: £7,563.01. Twelve months gave £8,832.82.
        (2025, with_pension(160, support=39), 8_481.68),
        # Permitted work: £12,000 + 12 × £400.14 - £5,200 - 55% of £10,166. By law
        # £444.22 less: ESA of £6,288.10, nine months of the element and of a work
        # allowance of £411. Nine months of the element with a year's work
        # allowance would be £678.15 above the law.
        (2025, with_pension(100, support=39, employment_income=10_166), 6_010.38),
        # The lower element's year, and the rebalanced amounts.
        (2015, claimant(work_related=39), 12_000 + 12 * 317.82),
        (2026, with_pension(85, support=39), 12_000 + 12 * 424.90 - 4_420),
    ],
)
def test_universal_credit_keeps_the_report_after_assessment_weeks(year, facts, uc):
    homes = [
        ("ENGLAND", [[{**facts, "esa_contrib_assessed_assessment_phase_weeks": 13}]]),
        ("ENGLAND", [[{**facts, "esa_contrib_use_assessed_award": False}]]),
    ]
    sim = simulate(year, homes, home_inputs=COUNCIL_TENANT)
    assert sim.calculate("esa_contrib", year).tolist() == [0, 0]
    assert sim.calculate("universal_credit", year).tolist() == pytest.approx(
        [uc] * 2, abs=0.01
    )


def test_each_familys_own_claim_decides_about_assessment_weeks():
    # Families in one home: £92.05 × 13 + £140.55 × 39 without a claim. The
    # elements belong to a couple, so with a claim both partners keep the report,
    # but not where the partner's own facts are incomplete.
    person = claimant(39, assessment=13, esa_contrib_reported=100)
    partner = claimant(52, esa_contrib_reported=200)
    short = claimant(38, assessment=13, esa_contrib_reported=100)
    families = [[person], [person], [person, partner], [person, partner]]
    sim = simulate(2025, [("ENGLAND", [*families, [short, partner]])])
    claims = np.array([True, False, True, False, True])
    sim.set_input("would_claim_uc", 2025, claims)
    split, full = 6_678.10, 7_308.60
    assert sim.calculate("esa_contrib", 2025).tolist() == pytest.approx(
        [100, split, 100, 200, split, full, 100, full], abs=0.01
    )
    elements = sim.calculate("uc_LCWRA_element", 2025)[claims]
    assert elements.tolist() == pytest.approx([0, 0, 12 * 423.27], abs=0.01)


@pytest.mark.parametrize(
    "year, decision, group, element, monthly",
    [
        (2025, "uc_limited_capability_for_WRA", "support", "uc_LCWRA_element", 423.27),
        (2026, "uc_limited_capability_for_WRA", "support", "uc_LCWRA_element", 429.80),
        (
            2015,
            "uc_limited_capability_for_work",
            "work_related",
            "uc_LCW_element",
            126.11,
        ),
    ],
)
def test_an_entered_decision_counts_all_year(year, decision, group, element, monthly):
    person = claimant(**{group: 39}, assessment=13, **{decision: True})
    sim = simulate(year, [("ENGLAND", [[person]])])
    assert sim.calculate(element, year)[0] == pytest.approx(12 * monthly, abs=0.01)


@pytest.mark.parametrize(
    "year, facts, override",
    [
        # Enter a complete year so the override has an element to remove.
        (2015, {"work_related": 52}, "uc_limited_capability_for_work"),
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
    # Both the paid and nil awards must cover the year.
    others = (
        with_pension(200, work_related=52),
        with_pension(400, work_related=52),
        with_pension(400),
    )
    simulation = simulate(
        year, [(nation, [[other, worker, child]]) for other in others]
    )
    award = simulation.calculate("esa_contrib", year)[::3]
    assert (award > 0).tolist() == [True, False, False]
    assert simulation.calculate(condition, year)[::3].tolist() == [True, True, False]


@pytest.mark.parametrize(
    "year, facts, rent, region, expected",
    [
        (2020, claimant(1), 26_400, "LONDON", 15_410),
        (2026, claimant(26), 26_400, "LONDON", 16_967),
        (2025, claimant(26, employment_income=3900), 21_500, "NORTH_EAST", 14_753),
        (2025, claimant(1), 24_000, "NORTH_EAST", 14_753),
        (2025, with_pension(5.54, support=22, age=23), 0, "NORTH_EAST", 3515.68),
        (2025, with_pension(67.52, assessment=13, age=43), 0, "NORTH_EAST", 1290.64),
        (2025, with_pension(75.39, work_related=12, age=32), 0, "NORTH_EAST", 881.40),
    ],
)
def test_partial_year_keeps_uc(year, facts, rent, region, expected):
    sim = simulate(
        year,
        [("ENGLAND", [[facts]])],
        home_inputs={**COUNCIL_TENANT, "rent": rent, "region": region},
    )
    assert sim.calculate("universal_credit", year)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize(
    "age, weeks, name, amount",
    [
        (50, 4, "universal_credit", 14820.12),
        (70, 4, "pension_credit", 21804.64),
        (50, 1, "child_benefit", 1354.60),
    ],
)
def test_mixed_groups_keep_child_amounts(age, weeks, name, amount):
    student = claimant(
        support=weeks,
        work_related=52 - weeks,
        pension=270,
        age=18,
        current_education="POST_SECONDARY",
        pip_dl_category="ENHANCED",
    )
    family = [{"age": age, "is_parent": True}, student]
    sim = simulate(2025, [("ENGLAND", [family])])
    assert sim.calculate(name, 2025)[0] == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize(
    "year, person, report",
    [
        (2017, claimant(work_related=30), 3064.50),
        (2017, claimant(assessment=5, work_related=4, age=23), 521.10),
        (2017, claimant(work_related=52), 52 * 102.15),
        (2025, claimant(assessment=13, age=25), 947.70),
        (2025, claimant(assessment=13, support=39, age=25), 947.70 + 39 * 140.55),
        (2025, claimant(52, pension=185, private_pension_income=7020), 6008.60),
        (2025, claimant(assessment=13, work_related=10), 4744.30),
    ],
)
def test_report_survives_ambiguous_facts(year, person, report):
    [paid] = award(year, {**person, "esa_contrib_reported": report})
    assert paid == pytest.approx(report, abs=0.01)


def test_assessment_requires_39_more_weeks_in_one_group():
    # The final phase can be capped, but cannot be made up from two groups.
    people = [
        claimant(assessment=13, support=w, esa_contrib_reported=100)
        for w in (38, 39, 40)
    ]
    people.append(
        claimant(assessment=13, support=38, work_related=1, esa_contrib_reported=100)
    )
    annual = 13 * 92.05 + 39 * 140.55
    assert award(2025, *people) == pytest.approx([100, annual, annual, 100], abs=0.01)


def test_missing_conditions_keep_report():
    person = claimant(52, esa_contrib_reported=7308.60)
    del person["esa_contrib_assessed_conditions_met"]
    assert award(2025, person) == pytest.approx([7308.60], abs=0.01)


def test_changed_pension_keeps_taxable_report():
    person = claimant(
        52, pension=185, private_pension_income=7020, esa_contrib_reported=6008.60
    )
    sim = simulate(2025, [("ENGLAND", [[person]])])
    assert sim.calculate("income_tax", 2025)[0] == pytest.approx(91.72, abs=0.01)


def test_partial_year_keeps_income_support():
    parent = claimant(work_related=1, is_parent=True, income_support_reported=100)
    sim = simulate(
        2025,
        [("ENGLAND", [[parent, {"age": 2}]])],
        family_inputs={"would_claim_uc": False},
    )
    assert sim.calculate("income_support", 2025)[0] == pytest.approx(4786.60, abs=0.01)


def test_incomplete_hospital_year_keeps_housing_benefit():
    patient = with_pension(
        400, support=51, age=55, housing_benefit_reported=1, **{IN_HOSPITAL: True}
    )
    homes = [
        ("SCOTLAND", [[{**patient, "esa_contrib_use_assessed_award": switch}]])
        for switch in (True, False)
    ]
    sim = simulate(
        2026, homes, family_inputs={"would_claim_uc": False}, home_inputs=COUNCIL_TENANT
    )
    on, off = sim.calculate("housing_benefit", 2026)
    assert on == off


def test_partial_year_keeps_heating_payment():
    sim = simulate(2025, [("SCOTLAND", [[claimant(26)]])])
    assert sim.calculate("winter_heating_payment", 2025)[0] == 0


def test_partial_year_keeps_childcare():
    family = [
        claimant(work_related=1, in_work=True, employment_income=30000),
        {"age": 45, "esa_contrib_reported": 4000},
        {"age": 3, "childcare_expenses": 4600},
    ]
    sim = simulate(2019, [("ENGLAND", [family])])
    assert sum(sim.calculate("tax_free_childcare", 2019)) == pytest.approx(
        920, abs=0.01
    )


CURRENT = "tax_credits_current_year_income"
PREVIOUS = "tax_credits_previous_year_income"
RELEVANT = "tax_credits_relevant_income"
APPLICABLE = "tax_credits_applicable_income"


def tax_credit_families(year, *entries, pay=14_200, nation="ENGLAND", **facts):
    """One home. Each family has a person with an award, a partner who works
    and a child, and the inputs of its own entry."""
    people, benunits = {}, {}
    for f, entry in enumerate(entries):
        family = {
            f"person{f}": claimant(**{"work_related": 52, **facts}),
            f"partner{f}": {
                "age": 40,
                "employment_income": pay,
                "hours_worked": 1600,
                "working_tax_credit_reported": 1,
            },
            f"child{f}": {"age": 6},
        }
        people.update(family)
        benunits[f"family{f}"] = {
            "members": list(family),
            "would_claim_WTC": True,
            "would_claim_uc": False,
            **entry,
        }
    return Simulation(
        situation={
            group: {
                name: {k: v if k == "members" else {year: v} for k, v in inputs.items()}
                for name, inputs in members.items()
            }
            for group, members in (
                ("people", people),
                ("benunits", benunits),
                ("households", {"home": {"members": list(people), "country": nation}}),
            )
        }
    )


@pytest.mark.parametrize(
    "entry, relevant, award",
    [
        # SI 2002/2008 reg 7: 366 days × (£5.36 + £5.50 + £2.22) = £4,787.28, less
        # 41% of the income above £6,420, rounded down to the penny. This year's
        # income is £14,200 + 52 × £73.10 = £18,001.20.
        # Without an entry assume last year's pay of £14,200 (TCA s.7(3)).
        # A rise of £3,801.20, less the £2,500 ignored. 41% of £9,081.20 is
        # £3,723.29.
        ({}, 15_501.20, 1_063.99),
        ({PREVIOUS: -1}, 15_501.20, 1_063.99),
        ({PREVIOUS: 14_200}, 15_501.20, 1_063.99),
        # An income of nothing last year is an entry.
        ({PREVIOUS: 0}, 15_501.20, 1_063.99),
        # A rise of £1,001.20 is ignored. 41% of £10,580 is £4,337.80.
        ({PREVIOUS: 17_000}, 17_000, 449.48),
        # After a fall of £3,998.80, £2,500 is added: 41% of £14,081.20 is more
        # than the maximum.
        ({PREVIOUS: 22_000}, 20_501.20, 0),
        # An entered income stands. 41% of £5,580 is £2,287.80, of £8,080
        # £3,312.80, and of £3,580 £1,467.80.
        ({CURRENT: 12_000}, 12_000, 2_499.48),
        ({CURRENT: 12_000, PREVIOUS: 20_000}, 14_500, 1_474.48),
        ({RELEVANT: 10_000}, 10_000, 3_319.48),
        ({RELEVANT: 10_000, PREVIOUS: 14_200}, 10_000, 3_319.48),
        # Entering applicable income leaves £18,001.20 - £2,500 relevant.
        ({APPLICABLE: 15_501.20}, 15_501.20, 1_063.99),
        ({APPLICABLE: 10_000, PREVIOUS: 14_200}, 15_501.20, 3_319.48),
    ],
)
def test_tax_credits_compare_a_worked_out_award_with_last_year(entry, relevant, award):
    sim = tax_credit_families(2019, entry)
    assert sim.calculate("esa_contrib", 2019)[0] == pytest.approx(3_801.20, abs=0.01)
    assert sim.calculate(RELEVANT, 2019)[0] == pytest.approx(relevant, abs=0.01)
    assert sim.calculate("working_tax_credit_pre_minimum", 2019)[0] == pytest.approx(
        award, abs=0.01
    )


@pytest.mark.parametrize(
    "entries, incomes, awards",
    [
        # Each missing entry gives £18,001.20 - £2,500 under s.7(3),
        # hence £4,787.28 - £3,723.29 as above.
        (({PREVIOUS: 14_200}, {}), (15_501.20, 15_501.20), (1_063.99, 1_063.99)),
        (({}, {PREVIOUS: 17_000}), (15_501.20, 17_000), (1_063.99, 449.48)),
        (
            ({}, {PREVIOUS: 0}, {}),
            (15_501.20, 15_501.20, 15_501.20),
            (1_063.99, 1_063.99, 1_063.99),
        ),
    ],
)
def test_each_familys_own_entry_of_last_years_income_decides(entries, incomes, awards):
    sim = tax_credit_families(2019, *entries)
    assert sim.calculate(CURRENT, 2019) == pytest.approx(18_001.20, abs=0.01)
    assert sim.calculate(RELEVANT, 2019).tolist() == pytest.approx(incomes, abs=0.01)
    assert sim.calculate(
        "working_tax_credit_pre_minimum", 2019
    ).tolist() == pytest.approx(awards, abs=0.01)


@pytest.mark.parametrize(
    "facts",
    [
        {"esa_contrib_use_assessed_award": False},
        {"esa_contrib_assessed_conditions_met": False},
        {"work_related": 51},
    ],
)
def test_tax_credits_without_a_worked_out_award(facts):
    # £14,200 of pay and a reported £1,000: £15,200, which is £1,200 more than
    # last year's and £2,800 more. 41% of £8,780 is £3,599.80, of £7,580 £3,107.80
    # and of £6,280 £2,574.80.
    entries = ({}, {PREVIOUS: 14_000}, {PREVIOUS: 12_400})
    sim = tax_credit_families(2019, *entries, esa_contrib_reported=1_000, **facts)
    assert sim.calculate(RELEVANT, 2019).tolist() == [15_200, 14_000, 12_700]
    assert sim.calculate(
        "working_tax_credit_pre_minimum", 2019
    ).tolist() == pytest.approx([1_187.48, 1_679.48, 2_212.48], abs=0.01)


@pytest.mark.parametrize(
    "year, weekly, compared",
    [
        # £14,200 + 52 weeks less the rise that is ignored: £5,000 in 2015-16 and
        # £2,500 from 2016-17.
        (2015, 102.15, 14_511.80),
        (2016, 102.15, 17_011.80),
        (2023, 84.80, 16_109.60),
        (2024, 90.50, 16_406.00),
    ],
)
def test_worked_out_award_and_the_rise_disregard_of_each_year(year, weekly, compared):
    sim = tax_credit_families(year, {PREVIOUS: 14_200}, {})
    assert sim.calculate(CURRENT, year) == pytest.approx(14_200 + 52 * weekly, abs=0.01)
    assert sim.calculate(RELEVANT, year).tolist() == pytest.approx(
        # The same £14,200 is assumed when omitted. Both use the sums above.
        [compared, compared],
        abs=0.01,
    )


def test_last_years_income_replaces_a_report_and_a_carers_benefit():
    # Support group: 52 × £111.65 = £5,805.80 in place of a reported £3,000, and in
    # place of Carer's Allowance of 52 × £66.15 = £3,439.80. £2,500 is ignored.
    entries = ({PREVIOUS: 14_200}, {})
    support = {"work_related": 0, "support": 52}
    sim = tax_credit_families(2019, *entries, esa_contrib_reported=3_000, **support)
    assert sim.calculate(RELEVANT, 2019).tolist() == pytest.approx(
        # TCA s.7(3): £17,200 becomes £14,200 + £5,805.80 - £2,500 = £17,505.80.
        [17_505.80, 17_505.80],
        abs=0.01,
    )
    sim = tax_credit_families(
        2019,
        *entries,
        care_hours=40,
        cares_for_severely_disabled_person=True,
        would_claim_carers_allowance=True,
        **support,
    )
    assert sim.calculate(RELEVANT, 2019).tolist() == pytest.approx(
        # £17,639.80 becomes £14,200 + £5,805.80 - £2,500 = £17,505.80.
        [17_505.80, 17_505.80],
        abs=0.01,
    )


def test_best_start_foods_follow_the_income_of_the_tax_credit_award():
    # SSI 2019/193 reg 10(3) takes relevant income from s.7(3). In 2023-24 Child
    # Tax Credit alone qualifies up to £18,725. £15,000 + 52 × £129.50 less £2,500 is
    # £19,234. The family without an entry moves from £15,000 (eligible)
    # to £19,234 (ineligible) under the same calculation.
    family = {
        "would_claim_CTC": True,
        "would_claim_WTC": False,
    }
    sim = tax_credit_families(
        2023,
        {**family, PREVIOUS: 15_000},
        family,
        pay=15_000,
        nation="SCOTLAND",
        work_related=0,
        support=52,
        child_tax_credit_reported=1,
    )
    assert sim.calculate(RELEVANT, 2023).tolist() == pytest.approx([19_234, 19_234])
    assert sim.calculate("best_start_foods_qualifying_benefit", 2023).tolist() == [
        False,
        False,
    ]


@pytest.mark.parametrize("year", [2016, 2019, 2023, 2025, 2026])
def test_missing_weekly_pension_and_overlaps_keep_the_report(year):
    main, _, support, _ = RATES[year]
    annual = 52 * (main + support)
    people = []
    for pension in (85, 85.01, 20000 / 52):
        person = claimant(52, private_pension_income=52 * pension)
        del person["esa_contrib_assessed_weekly_pension"]
        people.append(person)
    people.extend(
        [
            claimant(52, private_pension_income=20000, pension=0),
            claimant(52, widowed_parents_allowance_reported=7527),
            claimant(52, maternity_allowance_reported=5626),
            claimant(51),
            claimant(52),
        ]
    )
    assert award(year, *people) == pytest.approx(
        [annual, 0, 0, annual, 0, 0, 0, annual], abs=0.01
    )


@pytest.mark.parametrize("year", [2016, 2019, 2023, 2025, 2026])
def test_hospital_fallback_depends_on_group_and_year(year):
    main, _, support, _ = RATES[year]
    patients = [
        claimant(**facts, **{IN_HOSPITAL: True})
        for facts in (dict(support=52), dict(work_related=52), dict(assessment=52))
    ]
    usual = 0 if year < 2017 else 52 * main
    assert award(year, *patients, claimant(52)) == pytest.approx(
        [0, usual, usual, 52 * (main + support)], abs=0.01
    )


def test_prior_year_pension_cannot_resolve_this_years_deduction():
    person = claimant(52, private_pension_income=20000)
    person["esa_contrib_assessed_weekly_pension"] = {2024: 0}
    assert award(2025, person) == pytest.approx([0], abs=0.01)


@pytest.mark.parametrize(
    "entries, annual",
    [
        # The pension ended before 2025-26. £12,000 + 12 × (£400.14 + £423.27) less
        # ESA of £7,308.60 leaves Universal Credit of £14,572.32.
        ({2024: 200}, 0),
        ({2024: 200}, 4_420),
        ({}, 0),
        ({2024: 200, 2025: 0}, 0),
    ],
)
def test_an_earlier_pension_takes_nothing_off(entries, annual):
    person = claimant(52, private_pension_income=annual)
    person["esa_contrib_assessed_weekly_pension"] = entries
    sim = simulate(2025, [("ENGLAND", [[person]])], home_inputs=COUNCIL_TENANT)
    assert sim.calculate("esa_contrib", 2025)[0] == pytest.approx(7_308.60, abs=0.01)
    assert sim.calculate("universal_credit", 2025)[0] == pytest.approx(
        14_572.32 - annual, abs=0.01
    )


def test_this_years_pension_counts_beside_an_earlier_one():
    # Half of £15 over £85, not of £115.
    person = claimant(52)
    person["esa_contrib_assessed_weekly_pension"] = {2024: 200, 2025: 100}
    assert award(2025, person) == pytest.approx([52 * 133.05], abs=0.01)


def test_support_component_of_new_and_saved_claims_in_2017():
    # A new claim: 52 × £73.10 + 39 × £36.20 = £5,213.00 (SI 2017/204 reg 3(4)).
    # A year in the support group began before: 52 × (£73.10 + £36.55) (SI
    # 2017/260 art 27). From April 2018 both have £37.65 (SI 2018/281 art 28).
    people = claimant(39, assessment=13), claimant(52)
    assert award(2017, *people) == pytest.approx([5_213.00, 5_701.80], abs=0.01)
    assert award(2018, *people) == pytest.approx(
        [52 * 73.10 + 39 * 37.65, 52 * 110.75], abs=0.01
    )
    # With Universal Credit the report stands, here the same amount.
    person = claimant(39, assessment=13, esa_contrib_reported=5_213)
    assert award(2017, person, family_inputs={}) == [5_213]


def test_work_group_carer_keeps_reported_basis_for_working_tax_credit():
    family = [
        claimant(
            work_related=52,
            care_hours=40,
            cares_for_severely_disabled_person=True,
            would_claim_carers_allowance=True,
        ),
        {
            "age": 40,
            "employment_income": 9000,
            "hours_worked": 1600,
            "working_tax_credit_reported": 1,
            "child_tax_credit_reported": 1,
        },
        {"age": 6},
    ]
    sim = simulate(
        2019,
        [("ENGLAND", [family])],
        family_inputs={
            "would_claim_WTC": True,
            "would_claim_CTC": True,
            "would_claim_uc": False,
            "WTC_maximum_rate": 4780,
        },
    )
    # TCA s.7(3): £9,000 + £3,801.20 - £2,500 - £6,420 = £3,881.20.
    # SI 2002/2008 reg 7: round 41% down to £1,591.29. The old £2,311.89
    # becomes £4,780 - £1,591.29 = £3,188.71.
    assert sim.calculate("working_tax_credit", 2019)[0] == pytest.approx(
        3188.71, abs=0.001
    )
    assert sim.calculate("esa_contrib", 2019)[0] == pytest.approx(3801.20, abs=0.01)


# TCA s.7(3), with the support rate and the £2,500 rise disregard:
# 2016: £12,229.20 becomes £9,000 + 52 × £109.30 - £2,500 = £12,183.60.
# 2019: £12,439.80 becomes £9,000 + 52 × £111.65 - £2,500 = £12,305.80.
# 2023: £12,991 becomes £9,000 + 52 × £129.50 - £2,500 = £13,234.
@pytest.mark.parametrize(
    "year,weekly", [(2016, 109.30), (2019, 111.65), (2023, 129.50)]
)
def test_tax_credit_taper_keeps_carer_income_before_esa(year, weekly):
    family = [
        claimant(
            52,
            care_hours=40,
            cares_for_severely_disabled_person=True,
            would_claim_carers_allowance=True,
        ),
        {"age": 40, "employment_income": 9000},
        {"age": 6},
    ]
    sim = simulate(
        year,
        [("ENGLAND", [family])],
        family_inputs={
            "would_claim_WTC": True,
            "would_claim_CTC": True,
            "would_claim_uc": False,
        },
    )
    assert sim.calculate("tax_credits_applicable_income", year)[0] == pytest.approx(
        9000 + weekly * 52 - 2500, abs=0.01
    )
    assert sim.calculate("carers_allowance", year)[0] == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize("year", [2023, 2025, 2026])
def test_scottish_uc_tenant_keeps_full_reduction(year):
    homes = [
        (
            "SCOTLAND",
            [
                [
                    claimant(
                        weeks,
                        uc_limited_capability_for_WRA=True,
                        council_tax_benefit_reported=100,
                    )
                ]
            ],
        )
        for weeks in (51, 52)
    ]
    sim = simulate(
        year,
        homes,
        family_inputs={"would_claim_uc": True},
        home_inputs={**COUNCIL_TENANT, "council_tax": 1500, "savings": 0},
    )
    assert sim.calculate("council_tax_reduction", year).tolist() == pytest.approx(
        [1500, 1500], abs=0.01
    )


@pytest.mark.parametrize(
    "support_weeks, work_weeks, uc, weekly, reduction",
    [
        ((52,), 0, True, 92.05 + 48.50 + 21.20, 1500),
        ((52, 0), 0, True, 144.65 + 48.50 + 30.25, 1500),
        ((0, 52), 0, True, 144.65 + 48.50 + 30.25, 1500),
        # Both awards count as income, but only one component is due.
        ((52, 52), 0, True, 144.65 + 48.50 + 30.25, 1500 - 0.2 * 57.70 * 52),
        # The work-related group: £36.55, and no disability premium.
        ((0,), 52, True, 92.05 + 36.55, 1500),
        # The same component without Universal Credit: £140.55 a week of ESA is
        # below £161.75.
        ((52,), 0, False, 92.05 + 48.50 + 21.20, 1500),
        ((0,), 52, False, 92.05 + 36.55, 1500),
    ],
)
def test_scottish_component_replaces_disability_premium(
    support_weeks, work_weeks, uc, weekly, reduction
):
    # SSI 2021/249 Schedule 1 paragraphs 12(8), 14 and 18 to 24.
    family = [
        claimant(
            support=weeks,
            work_related=work_weeks,
            is_disabled_for_benefits=True,
            council_tax_benefit_reported=100,
        )
        for weeks in support_weeks
    ]
    sim = simulate(
        2025,
        [("SCOTLAND", [family])],
        family_inputs={"would_claim_uc": uc},
        home_inputs={**COUNCIL_TENANT, "council_tax": 1500, "savings": 0},
    )
    assert sim.calculate("council_tax_reduction", 2025)[0] == pytest.approx(
        reduction, abs=0.01
    )
    amount = sim.calculate("council_tax_reduction_working_age_applicable_amount", 2025)
    assert amount[0] == pytest.approx(52 * weekly, abs=0.01)


DISABLED = {"is_disabled_for_benefits": True}
APPLICANT = {"is_council_tax_reduction_applicant": True}


@pytest.mark.parametrize(
    "family, weekly",
    [
        # The applicant's award: no disability premium (para 12(8)(a)), the
        # enhanced premium (para 14(1)(a)) and the component (para 22).
        ([claimant(52, **DISABLED, **APPLICANT), {"age": 50}], 48.50 + 30.25),
        ([claimant(52, **APPLICANT), {"age": 50}], 48.50 + 30.25),
        # Only the partner's: a disability premium that is due stays and rules
        # the component out (para 20(1)).
        ([claimant(52, **DISABLED), {"age": 50, **APPLICANT}], 61.65),
        ([claimant(52), {"age": 50, **DISABLED, **APPLICANT}], 61.65),
        # With no disability premium, the component alone.
        ([claimant(52), {"age": 50, **APPLICANT}], 48.50),
        # One component and one enhanced premium, whoever applies.
        ([claimant(52, **DISABLED), claimant(52, **APPLICANT)], 48.50 + 30.25),
        # Nobody is named, so the couple choose the better applicant.
        ([claimant(52, **DISABLED), {"age": 50}], 48.50 + 30.25),
        # The enhanced premium is already due. The disability premium of a
        # partner who applies is worth more than the component.
        (
            [claimant(52, **DISABLED, pip_dl_category="ENHANCED"), {"age": 50}],
            61.65 + 30.25,
        ),
        # No disability premium in the assessment phase either: the applicant is
        # treated as having limited capability for work (SI 2013/379 reg 26).
        (
            [claimant(39, assessment=13, **DISABLED, **APPLICANT), {"age": 50}],
            39 * (48.50 + 30.25) / 52,
        ),
        ([claimant(assessment=52, **DISABLED, **APPLICANT), {"age": 50}], 0),
        # A partner in that phase doesn't stop the applicant's premium.
        ([claimant(assessment=52, **DISABLED), {"age": 50, **APPLICANT}], 61.65),
        # Only the partner reaches the support group, 13 weeks into the year.
        ([claimant(39, assessment=13), {"age": 50, **APPLICANT}], 48.50 * 39 / 52),
        # The applicant's own group counts (para 20(2)).
        ([claimant(52), claimant(work_related=52, **APPLICANT)], 36.55),
        ([claimant(52, **APPLICANT), claimant(work_related=52)], 48.50 + 30.25),
        # The work-related group: the component, no enhanced premium.
        ([claimant(work_related=52, **DISABLED, **APPLICANT), {"age": 50}], 36.55),
        ([claimant(work_related=52), {"age": 50, **APPLICANT}], 36.55),
        ([claimant(work_related=52, **DISABLED), {"age": 50, **APPLICANT}], 61.65),
        # Until the applicant reaches a group, the partner's component counts.
        (
            [
                claimant(52),
                claimant(work_related=39, assessment=13, **DISABLED, **APPLICANT),
            ],
            (13 * 48.50 + 39 * 36.55) / 52,
        ),
    ],
)
def test_scottish_couple_without_uc_follows_the_applicant(family, weekly):
    # SSI 2021/249 Schedule 1 paragraphs 12(8), 14 and 18 to 24.
    sim = simulate(
        2025,
        [("SCOTLAND", [family])],
        family_inputs={"would_claim_uc": False},
        home_inputs={**COUNCIL_TENANT, "council_tax": 1500},
    )
    amount = sim.calculate("council_tax_reduction_working_age_applicable_amount", 2025)
    assert amount[0] == pytest.approx(52 * (144.65 + weekly), abs=0.01)


def test_scottish_uc_couple_gets_the_higher_component():
    # Para 20(3): the support component, whoever applies.
    for groups in ((52, 0), (0, 52)):
        family = [claimant(support=s, work_related=52 - s) for s in groups]
        family[0].update(APPLICANT)
        sim = simulate(2025, [("SCOTLAND", [family])], home_inputs=COUNCIL_TENANT)
        amount = sim.calculate(
            "council_tax_reduction_working_age_applicable_amount", 2025
        )
        assert amount[0] == pytest.approx(52 * (144.65 + 48.50 + 30.25), abs=0.01)


# Work-related activity component and enhanced premium for a single person, in
# SSI 2012/303 and, from 2022-23, SSI 2021/249. Wales has the same premium (WSI
# 2013/3029), and another component where a second one is given.
COUNCIL_TAX_RATES = {
    2015: (29.05, 15.75),
    2016: (29.05, 15.75),
    2017: (29.05, 15.90, 29.35),
    2018: (29.05, 16.40, 29.35),
    2019: (29.05, 16.80, 29.35),
    2020: (29.55, 17.10, 29.35),
    2021: (29.70, 17.20),
    2022: (30.60, 17.75),
    2023: (33.70, 19.55),
    2024: (35.95, 20.85),
    2025: (36.55, 21.20),
    2026: (37.95, 22.00),
}


@pytest.mark.parametrize("year", list(COUNCIL_TAX_RATES))
@pytest.mark.parametrize("nation", ["SCOTLAND", "WALES", "ENGLAND"])
def test_component_without_uc_in_each_year(nation, year):
    # The support component is the same as the allowance's.
    homes = [
        (nation, [[claimant(**facts)]])
        for facts in (
            {"support": 52},
            {"work_related": 52},
            {"assessment": 52},
            {"support": 39, "assessment": 13},
            {},
        )
    ]
    sim = simulate(year, homes, family_inputs=NO_UC)
    amounts = sim.calculate("council_tax_reduction_working_age_applicable_amount", year)
    work, enhanced, *welsh_work = COUNCIL_TAX_RATES[year]
    if nation == "WALES" and welsh_work:
        [work] = welsh_work
    support = RATES[year][2] + enhanced
    due = [52 * support, 52 * work, 0, 39 * support, 0]
    if nation == "ENGLAND":
        due = [0] * 5
    assert (amounts - amounts[-1]).tolist() == pytest.approx(due, abs=0.01)


@pytest.mark.parametrize("uc", [False, True])
@pytest.mark.parametrize(
    "year, pension, reduction",
    [
        # £84.80 + £33.70 = £118.50 a week against £84.80 of ESA and the pension.
        (2023, 30, 1_500),
        (2023, 33.70, 1_500),
        # £1 too much: 20% of £52.
        (2023, 34.70, 1_489.60),
        # 20% of (£60 - £36.55) × 52 = £243.88.
        (2025, 60, 1_256.12),
        (2025, 36.55, 1_500),
        (2025, 37.55, 1_489.60),
        # The rate of 2026-27 is £37.95.
        (2026, 38.95, 1_489.60),
    ],
)
def test_scottish_reduction_of_the_work_related_group(year, pension, reduction, uc):
    person = with_pension(
        pension, work_related=52, age=29, council_tax_benefit_reported=100
    )
    sim = simulate(
        year,
        [("SCOTLAND", [[person]])],
        family_inputs={"would_claim_uc": uc},
        home_inputs={**COUNCIL_TENANT, "council_tax": 1500, "savings": 0},
    )
    assert sim.calculate("council_tax_reduction", year)[0] == pytest.approx(
        reduction, abs=0.01
    )


@pytest.mark.parametrize("nation", ["SCOTLAND", "WALES"])
@pytest.mark.parametrize("group", ["support", "work_related"])
def test_award_alone_keeps_the_full_reduction_in_earlier_years(nation, group):
    # 2019-20, before Scotland's present scheme: the component covers what the
    # award has above the personal allowance of £73.10.
    person = claimant(**{group: 52}, council_tax_benefit_reported=100)
    sim = simulate(
        2019,
        [(nation, [[person]])],
        family_inputs=NO_UC,
        home_inputs={"council_tax": 1500, "savings": 0},
    )
    assert sim.calculate("council_tax_reduction", 2019)[0] == pytest.approx(
        1_500, abs=0.01
    )


@pytest.mark.parametrize(
    "facts, component",
    [({"support": 52}, 48.50), ({"work_related": 52}, 36.55), ({"assessment": 52}, 0)],
)
def test_london_component_follows_the_group_of_the_award(facts, component):
    # Merton's Schedule 3 paragraphs 18 to 24, in 2025-26.
    sim = simulate(
        2025,
        [("ENGLAND", [[claimant(**facts)]])],
        family_inputs={"would_claim_uc": False},
        home_inputs={"region": "LONDON", "local_authority": "MERTON"},
    )
    assert sim.calculate("council_tax_reduction_esa_component", 2025)[
        0
    ] == pytest.approx(52 * component, abs=0.01)


def test_student_loan_leaves_a_worked_out_award_out():
    # SI 2009/470 reg 29(4)(g): the allowance never counts, however it is known.
    borrower = {
        "student_loan_plan": "PLAN_2",
        "files_tax_return": True,
        "employment_income": 40_000,
    }
    people = [
        claimant(52, **borrower),
        {"age": 50, "esa_contrib_reported": 7_308.60, **borrower},
        {"age": 50, **borrower},
    ]
    sim = simulate(2025, [("ENGLAND", [[person]]) for person in people])
    # 9% of £40,000 - £28,470.
    assert sim.calculate("student_loan_repayment", 2025).tolist() == pytest.approx(
        [1_037.70] * 3, abs=0.01
    )


def test_calculated_esa_with_no_previous_income_entry():
    sim = tax_credit_families(2019, {})
    # TCA s.7(3): £14,200 + 52 × £73.10 less £2,500.
    assert sim.calculate(RELEVANT, 2019)[0] == pytest.approx(15_501.2000, abs=0.01)
    # £4,787.28 less the penny-truncated 41% of £9,081.20.
    assert sim.calculate("working_tax_credit_pre_minimum", 2019)[0] == pytest.approx(
        1_063.99, abs=0.01
    )


@pytest.mark.parametrize("year, limit", [(2015, 5_000), (2019, 2_500)])
@pytest.mark.parametrize("reverse", [False, True])
def test_assessed_esa_rise_limit(year, limit, reverse):
    homes = []
    for penny in (-0.01, 0, 0.01):
        # Split the rise between joint claimants. Apply one disregard per claim.
        pair = [
            claimant(work_related=52, esa_contrib_calculated=1_000),
            claimant(support=52, esa_contrib_calculated=limit - 1_000 + penny),
        ]
        homes.append(("WALES", [[*reversed(pair)] if reverse else pair]))
    sim = simulate(year, homes, family_inputs={**NO_UC, PREVIOUS: -1})
    assert sim.calculate(RELEVANT, year).tolist() == pytest.approx(
        [0.0000, 0.0000, 0.0100], abs=0.001
    )
