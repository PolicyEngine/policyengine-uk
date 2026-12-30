"""Working Tax Credit for parents where one works and the other can't.

SI 2002/2005 reg. 4(1), second condition, third variation: 16 hours are enough
where the other partner is incapacitated under reg. 13(4) to (12), in
hospital, in prison or entitled to a carer benefit. Otherwise the couple needs
24 hours. Reg. 13(1)(c) has the same list for the childcare element.
"""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_uk import Simulation

REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]
EXCEPTION = "meets_wtc_childcare_partner_exception"
# Basic and second adult elements, SI 2002/2005 Sch. 2. For 2020-21 the
# Coronavirus Act 2020 s. 77 raised the basic element to £3,040.
BASIC_AND_COUPLE = {
    2015: (1_960, 2_010),
    2016: (1_960, 2_010),
    2017: (1_960, 2_010),
    2018: (1_960, 2_010),
    2019: (1_960, 2_010),
    2020: (3_040, 2_045),
    2021: (2_005, 2_060),
    2022: (2_070, 2_125),
    2023: (2_280, 2_340),
    2024: (2_435, 2_500),
}


def by_day(rate, year):
    """A year's element: the daily rate, rounded up to the penny, times the days
    (SI 2002/2008 reg. 7(3), Steps 1 and 2)."""
    days = 366 if year in (2015, 2019, 2023) else 365
    return -(-rate * 100 // days) * days / 100


def simulate(families, year=2024, together=False, regions=REGIONS, reform=None):
    """families: (adults, childcare cost for a child of 5, or None for no
    child). An adult is (hours a week, other inputs)."""
    people, units, homes = {}, {}, {}
    everyone = []
    for i, (adults, childcare) in enumerate(families):
        members = []
        for j, (hours, facts) in enumerate(adults):
            name = f"adult{i}_{j}"
            people[name] = {
                "age": {year: 35},
                "is_claimant_or_partner": {year: True},
                "hours_worked": {year: hours * 52},
                "employment_income": {year: hours * 52 * 8},
                **{key: {year: value} for key, value in facts.items()},
            }
            members.append(name)
        people[f"adult{i}_0"]["working_tax_credit_reported"] = {year: 1}
        if childcare is not None:
            people[f"child{i}"] = {
                "age": {year: 5},
                "childcare_expenses": {year: childcare},
            }
            members.append(f"child{i}")
        units[f"family{i}"] = {"members": members, "would_claim_uc": {year: False}}
        homes[f"home{i}"] = {
            "members": members,
            "region": {year: regions[i % len(regions)]},
        }
        everyone += members
    if together:
        homes = {"home": {"members": everyone}}
    return Simulation(
        situation={"people": people, "benunits": units, "households": homes},
        reform=reform,
    )


def maximum(families, year=2024, **options):
    return (
        simulate(families, year, **options).calculate("WTC_maximum_rate", year).tolist()
    )


def test_household_in_the_issue():
    # One partner works 16 hours at £8. The other gets Carer's Allowance.
    carer = (0, {"receives_carers_allowance": True, "carers_allowance": 4_258.80})
    simulation = simulate([([(16, {}), carer], 0)], regions=["LONDON"])
    # £4,938.45 - 41% x (£6,656 + £81.90 x 52 - £7,955) = £3,724.94.
    award = simulation.calculate("working_tax_credit", 2024)
    assert award[0] == pytest.approx(3_724.94, abs=0.01)


@pytest.mark.parametrize("year", range(2015, 2025))
def test_every_year_and_nation(year):
    carer = (0, {"receives_carers_allowance": True})
    families = [([(16, {}), carer], 0)] * 4 + [([(16, {}), (0, {})], 0)] * 4
    expected = sum(by_day(rate, year) for rate in BASIC_AND_COUPLE[year])
    assert maximum(families, year) == pytest.approx([expected] * 4 + [0] * 4)


@pytest.mark.parametrize(
    "facts, counted",
    [
        ({"dla": 100}, True),
        ({"pip": 100}, True),
        ({"attendance_allowance": 100}, True),
        ({"armed_forces_independence_payment": 100}, True),
        ({"sda": 100}, True),
        ({"incapacity_benefit": 100}, True),
        ({"is_disabled_for_benefits": True}, True),
        ({"adult_disability_payment": 100}, True),
        ({"carers_allowance_pre_overlap": 100}, True),
        ({"carer_support_payment_pre_overlap": 100}, True),
        ({EXCEPTION: True}, True),
        ({}, False),
        ({"pip": 0}, False),
        ({"pip": -100}, False),
        # A negative input for one benefit doesn't cancel another.
        ({"pip": 100, "dla": -500}, True),
        # Not on the list by itself.
        ({"maternity_allowance": 100}, False),
    ],
)
def test_each_award_of_the_other_partner(facts, counted):
    # £4,000 of childcare is £77 a week, rounded up, so the element adds 70% of
    # £4,004, £2,802.80.
    families = [([(16, {}), (0, facts)], 4_000), ([(0, facts), (16, {})], 4_000)]
    expected = (4_938.45 + 2_802.80) if counted else 0
    if "armed_forces_independence_payment" in facts:
        expected += 1_708.20  # The severe disability element, reg. 17(4).
    assert maximum(families) == pytest.approx([expected] * 2)


def test_who_the_exception_reaches():
    carer = {"receives_carers_allowance": True}
    families = [
        ([(15.9, {}), (0, carer)], 0),  # Under 16 hours.
        ([(16, carer), (0, {})], 0),  # The worker's own award.
        ([(16, carer), (0, carer)], 0),  # Both have one.
        ([(0, {}), (0, carer)], 0),  # Nobody works.
        ([(16, {}), (0, carer)], None),  # No child.
        ([(16, {}), (8, {})], 0),  # 24 hours together.
        ([(16, {}), (7.9, {})], 0),
        ([(16, {})], 0),  # A lone parent: £2,438.20 + £2,500.25.
    ]
    assert maximum(families) == pytest.approx(
        [0, 0, 4_938.45, 0, 0, 4_938.45, 0, 4_938.45]
    )


def test_another_family_in_the_home_has_its_own_answer():
    families = [
        ([(16, {}), (0, {})], 0),
        ([(16, {}), (0, {"receives_carers_allowance": True})], 0),
        ([(0, {"receives_carers_allowance": True})], None),
    ]
    assert maximum(families, together=True) == pytest.approx([0, 4_938.45, 0])


def test_a_dependent_young_persons_award_is_not_the_partners():
    people = {
        "worker": {
            "age": {2024: 40},
            "hours_worked": {2024: 16 * 52},
            "working_tax_credit_reported": {2024: 1},
            "is_claimant_or_partner": {2024: True},
        },
        "partner": {"age": {2024: 40}, "is_claimant_or_partner": {2024: True}},
        "child": {
            "age": {2024: 14},
            "dla": {2024: 1_000},
            "is_claimant_or_partner": {2024: False},
        },
    }
    family = {"members": list(people), "would_claim_uc": {2024: False}}
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {"family": family},
            "households": {"home": {"members": list(people)}},
        }
    )
    assert simulation.calculate("WTC_maximum_rate", 2024)[0] == 0


def test_years_before_2015_keep_the_disability_input():
    # The model has no Carer's Allowance rates for them.
    for disabled in [True, False]:
        partner = (0, {"is_disabled_for_benefits": disabled})
        simulation = simulate([([(16, {}), partner], 0)], 2013, regions=["LONDON"])
        # Other rules for ending legacy benefits have no 2013 values either.
        simulation.set_input("legacy_benefits_closed", 2013, [False])
        assert simulation.calculate("is_WTC_eligible", 2013)[0] == disabled


def test_a_reform_to_the_lower_hours():
    path = "gov.dwp.tax_credits.working_tax_credit.min_hours.lower"
    families = [([(16, {}), (0, {"pip": 100})], 0), ([(20, {}), (0, {"pip": 100})], 0)]
    assert maximum(families, reform={path: {"2024": 20}}) == pytest.approx(
        [0, 4_938.45]
    )


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    year=st.integers(2015, 2024),
    couples=st.lists(
        st.tuples(st.integers(0, 29), st.booleans(), st.integers(0, 29), st.booleans()),
        min_size=20,
        max_size=60,
    ),
)
def test_drawn_couples_with_a_child(year, couples):
    # First isolate the partner exception, then allow the worker’s own route.
    partner_only = {"pip": 100, "meets_wtc_schedule_1": False}
    families = [
        ([(h1, award if e1 else {}), (h2, award if e2 else {})], 0)
        for award in (partner_only, {"pip": 100})
        for h1, e1, h2, e2 in couples
    ]
    eligible = simulate(families, year).calculate("is_WTC_eligible", year)
    assert eligible.tolist() == [
        max(h1, h2) >= 16 and (h1 + h2 >= 24 or (h1 >= 16 and e2) or (h2 >= 16 and e1))
        for h1, e1, h2, e2 in couples
    ] + [
        max(h1, h2) >= 16 and (h1 + h2 >= 24 or e1 or e2) for h1, e1, h2, e2 in couples
    ]


# A partner entitled to Severe Disablement Allowance that a war widow's pension
# takes to nil. The premium in Housing Benefit then makes the exception (reg.
# 13(5)), and Housing Benefit counts Working Tax Credit as income.
def award_beside_a_nil_allowance(
    year, ages=(40, 50), housing_benefit_reported=0, disabled_worker=False, **family
):
    pension = {2018: 4_641, 2024: 5_881.20}[year]
    people = {
        "worker": {
            "age": {year: ages[0]},
            "hours_worked": {year: 832},
            "employment_income": {year: 9_152},
            "working_tax_credit_reported": {year: 1},
            "housing_benefit_reported": {year: housing_benefit_reported},
            "is_disabled_for_benefits": {year: disabled_worker},
        },
        "partner": {
            "age": {year: ages[1]},
            "sda_reported": {year: 1},
            "war_widows_pension": {year: pension},
        },
        "child": {"age": {year: 7}, "childcare_expenses": {year: 7_800}},
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": list(people),
                    "would_claim_uc": {year: False},
                    **{key: {year: value} for key, value in family.items()},
                }
            },
            "households": {
                "home": {
                    "members": list(people),
                    "region": {year: "LONDON"},
                    "tenure_type": {year: "RENT_FROM_COUNCIL"},
                    "rent": {year: 7_800},
                }
            },
        }
    )
    assert simulation.calculate("sda", year).sum() == 0
    return simulation.calculate("working_tax_credit", year)[0]


@pytest.mark.parametrize("entry", ["housing_benefit_reported", "housing_benefit"])
def test_a_housing_benefit_award_brings_the_premium(entry):
    # £2,438.20 + £2,500.25 + 70% x £7,800 - 41% x (£9,152 - £7,955).
    award = award_beside_a_nil_allowance(2024, **{entry: 1_000})
    assert award == pytest.approx(9_907.68, abs=0.01)


def test_no_housing_benefit_award_brings_no_premium():
    # A claim that income or capital rules out has no premium either.
    assert award_beside_a_nil_allowance(2024) == 0
    assert award_beside_a_nil_allowance(2024, housing_benefit=0) == 0
    claim = {
        "would_claim_housing_benefit": True,
        "in_specified_or_temporary_accommodation": True,
    }
    # HB remains payable on this new claim (SI 2002/2005 reg 13(5)).
    # £2,438.20 + £2,500.25 + 70% x £7,800 - 41% x (£9,152 - £7,955).
    assert award_beside_a_nil_allowance(2024, **claim) == pytest.approx(
        9_907.68, abs=0.01
    )


def test_the_pension_age_rules_have_no_disability_premium():
    # SI 2006/214 Sch. 3. The worker of 66 needs only 16 hours:
    # £3,971.20 - 41% x (£9,152 - £6,420), without the childcare element.
    award = award_beside_a_nil_allowance(2018, (66, 50), housing_benefit_reported=1)
    assert award == pytest.approx(2_851.08, abs=0.01)
    # From 2020 Pension Credit needs both partners over the age, but these
    # regulations need only one. £4,938.45 - 41% x (£9,152 - £7,955).
    award = award_beside_a_nil_allowance(2024, (67, 50), housing_benefit_reported=1)
    assert award == pytest.approx(4_447.68, abs=0.01)


def test_the_disability_input_counts_without_an_award():
    # £9,907.68 and the worker's own disabled worker element of £3,935 a year,
    # £10.79 a day for 365 days.
    award = award_beside_a_nil_allowance(2024, disabled_worker=True)
    assert award == pytest.approx(13_846.03, abs=0.01)


@pytest.mark.parametrize(
    "name",
    [
        "meets_housing_benefit_additional_earnings_disregard_conditions",
        "num_disabled_claimants_or_partners_for_legacy_benefits",
    ],
)
def test_the_premium_before_2015_keeps_the_disability_input(name):
    for disabled in [True, False]:
        partner = (16, {"is_disabled_for_benefits": disabled, "dla": 1_000})
        simulation = simulate([([partner], None)], 2014, regions=["LONDON"])
        assert simulation.calculate(name, 2014)[0] == disabled


@pytest.mark.parametrize("reverse", [False, True])
def test_new_housing_benefit_claim(reverse):
    # The first three claims retain HB after the £11,708 award (audit case).
    # £1 rent leaves no HB once WTC counts. The last income still leaves
    # some WTC if the exception is wrongly granted.
    cases = [
        (16, 0, 8_000, 9_200),
        (16.01, 15_999.99, 8_000, 9_200),
        (16, 16_000, 8_000, 9_200),
        (16, 16_000.01, 8_000, 9_200),
        (15.99, 0, 8_000, 9_200),
        (16, 0, 0, 9_200),
        (16, 0, 1, 9_200),
        (16, 0, 500, 35_000),
    ]
    people, families, homes = {}, {}, {}
    for i, (hours, capital, rent, pay) in enumerate(cases):
        worker, partner, child, other = [f"{name}{i}" for name in "wpco"]
        adults = {
            worker: {
                "age": {2024: 42},
                "hours_worked": {2024: hours * 52},
                "employment_income": {2024: pay},
                "working_tax_credit_reported": {2024: 1},
            },
            partner: {
                "age": {2024: 52},
                "sda_reported": {2024: 1},
                "war_widows_pension": {2024: 6_000},
            },
        }
        members = list(reversed(adults)) if reverse else list(adults)
        for member in members:
            people[member] = adults[member]
        for name, age in [(child, 9), (other, 6)]:
            members.append(name)
            people[name] = {"age": {2024: age}, "childcare_expenses": {2024: 5_200}}
        families[worker] = {
            "members": members,
            "would_claim_uc": {2024: False},
            "would_claim_housing_benefit": {2024: True},
            "in_specified_or_temporary_accommodation": {2024: True},
            "housing_benefit_assessable_capital": {2024: capital},
            "disability_premium": {2024: 3_151.20},
        }
        homes[worker] = {
            "members": members,
            "region": {2024: "LONDON"},
            "tenure_type": {2024: "RENT_FROM_COUNCIL"},
            "rent": {2024: rent},
        }
    simulation = Simulation(
        situation={"people": people, "benunits": families, "households": homes}
    )
    if reverse:
        simulation.calculate("housing_benefit", 2024)
    assert simulation.calculate("working_tax_credit", 2024) == pytest.approx(
        [11_708] * 3 + [0] * 5, abs=0.01
    )
    assert all(simulation.calculate("housing_benefit", 2024)[:3] > 0)
