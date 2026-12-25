"""Severe Disablement Allowance after the overlapping benefits rules (#3409).

SI 1979/597 reg 4(5)(a) deducts a contributory benefit from a non-contributory
one, and reg 12 deducts the whole of it, except additional pension and
graduated retirement benefit, from Severe Disablement Allowance. Reg 6(1) and
Schedule 1 para 4 deduct a war widow's or widower's pension.

The rates are the basic rate plus the highest age-related addition in SSCBA
1992 Schedule 4 Part III, typed in here from each April's text. The model
gives every recipient that addition.
"""

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

WEEKLY_RATE = {
    2015: 74.65 + 11.15,
    2016: 74.65 + 11.15,
    2017: 75.40 + 11.25,
    2018: 77.65 + 11.60,
    2019: 79.50 + 11.90,
    2020: 80.85 + 12.10,
    2021: 81.25 + 12.15,
    2022: 83.75 + 12.55,
    2023: 92.20 + 13.80,
    2024: 98.40 + 14.70,
    2025: 100.05 + 14.95,
    2026: 103.85 + 15.50,
}
OVERLAPPING = [
    "state_pension",
    "incapacity_benefit",
    "maternity_allowance",
    "jsa_contrib",
    "esa_contrib",
    "widowed_parents_allowance",
    "war_widows_pension",
]
NOT_OVERLAPPING = ["iidb", "afcs", "private_pension_income"]
REGIONS = ["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def simulate(people, year, reform=None, together=False):
    """One simulation of people who each live alone, or all in one household
    as separate benefit units."""
    names = [f"p{i}" for i in range(len(people))]
    groups = [names] if together else [[name] for name in names]
    return Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in person.items()}
                for name, person in zip(names, people)
            },
            "benunits": {f"b{name}": {"members": [name]} for name in names},
            "households": {
                f"h{i}": {
                    "members": group,
                    "region": {year: REGIONS[i % len(REGIONS)]},
                }
                for i, group in enumerate(groups)
            },
        },
        reform=reform,
    )


@pytest.mark.parametrize("year", sorted(WEEKLY_RATE))
def test_contributory_benefits_reduce_the_allowance_in_every_year_and_nation(year):
    full = WEEKLY_RATE[year] * 52
    people = []
    expected = []
    for name in OVERLAPPING:
        # One nation for each amount: nothing, part of the award, and more
        # than the award.
        for amount, left in [(0, full), (1_000, full - 1_000), (full + 1, 0)]:
            people.append({"age": 50, "sda_reported": 1, name: amount})
            expected.append(left)
    result = simulate(people, year).calculate("sda", year)
    assert list(result) == pytest.approx(expected, abs=0.02)


def test_a_pensioner_gets_the_pension_and_pension_credit_instead():
    # Issue #3409: £9,000 of State Pension exceeds £119.35 x 52 = £6,206.20.
    person = {"age": 75, "state_pension_reported": 9_000}
    simulation = simulate([person, {**person, "sda_reported": 100}], 2026)
    assert list(simulation.calculate("sda", 2026)) == [0, 0]
    without, with_report = simulation.calculate("pension_credit", 2026)
    assert without > 0
    assert with_report == pytest.approx(without, abs=0.01)


def test_the_exact_limit_leaves_nothing_and_a_pound_less_leaves_a_pound():
    full = 119.35 * 52
    people = [
        {"age": 50, "sda_reported": 1, "incapacity_benefit": amount}
        for amount in (full, full - 1, full + 1)
    ]
    result = simulate(people, 2026).calculate("sda", 2026)
    assert list(result) == pytest.approx([0, 1, 0], abs=0.01)


def test_additional_pension_does_not_reduce_the_allowance():
    person = {
        "age": 85,
        "sda_reported": 1,
        "basic_state_pension": 2_000,
        "additional_state_pension": 3_000,
    }
    result = simulate([person], 2026).calculate("sda", 2026)
    assert list(result) == pytest.approx([119.35 * 52 - 2_000], abs=0.02)


def test_another_persons_benefit_does_not_reduce_the_allowance():
    # A second family in the same household holds the pension.
    people = [
        {"age": 50, "sda_reported": 1},
        {"age": 75, "state_pension": 12_000},
    ]
    result = simulate(people, 2026, together=True).calculate("sda", 2026)
    assert list(result) == pytest.approx([119.35 * 52, 0], abs=0.02)


def test_no_report_and_a_negative_report_pay_nothing():
    people = [
        {"age": 50, "sda_reported": 0},
        {"age": 50, "sda_reported": -5},
        {"age": 50, "sda_reported": 0, "incapacity_benefit": 3_000},
    ]
    assert list(simulate(people, 2026).calculate("sda", 2026)) == [0, 0, 0]


def test_entitlement_survives_a_payment_reduced_to_nil():
    person = {"age": 50, "sda_reported": 1, "incapacity_benefit": 8_000}
    simulation = simulate([person], 2026)
    assert simulation.calculate("sda", 2026)[0] == 0
    assert simulation.calculate("sda_pre_overlap", 2026)[0] == pytest.approx(
        119.35 * 52, abs=0.02
    )


def test_a_reform_to_the_rate_moves_the_balance():
    reform = {"gov.dwp.sda.maximum": {"2026": 200}}
    person = {"age": 50, "sda_reported": 1, "incapacity_benefit": 1_400}
    result = simulate([person], 2026, reform=reform).calculate("sda", 2026)
    assert list(result) == pytest.approx([200 * 52 - 1_400], abs=0.02)


amounts = st.one_of(
    st.just(0),
    st.floats(0, 9_000, allow_nan=False).map(lambda amount: round(amount, 2)),
)


@settings(
    max_examples=6,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    year=st.sampled_from(sorted(WEEKLY_RATE)),
    people=st.lists(
        st.fixed_dictionaries(
            {
                "age": st.integers(40, 90),
                "sda_reported": st.sampled_from([0, 1, 4_000]),
                **{name: amounts for name in OVERLAPPING + NOT_OVERLAPPING},
            }
        ),
        min_size=8,
        max_size=30,
    ),
)
def test_the_balance_is_the_award_less_only_the_overlapping_benefits(year, people):
    result = simulate(people, year).calculate("sda", year)
    for person, paid in zip(people, result):
        award = WEEKLY_RATE[year] * 52 if person["sda_reported"] > 0 else 0
        overlap = sum(person[name] for name in OVERLAPPING)
        assert paid == pytest.approx(max(award - overlap, 0), abs=0.03)


def test_a_negative_input_does_not_offset_another_benefit():
    person = {
        "age": 50,
        "sda_reported": 1,
        "incapacity_benefit": -5_000,
        "maternity_allowance": 5_000,
    }
    result = simulate([person], 2026).calculate("sda", 2026)
    assert list(result) == pytest.approx([119.35 * 52 - 5_000], abs=0.02)


@pytest.mark.parametrize("year", [2015, 2021, 2026])
@pytest.mark.parametrize("pension", [2_000, 9_000])
def test_reducing_the_allowance_does_not_bring_back_a_carer_benefit(year, pension):
    # Reg 12 takes the unreduced allowance off Carer's Allowance.
    carer = {
        "age": 60,
        "care_hours": 40,
        "carers_allowance_reported": 1,
        "sda_reported": 1,
        "war_widows_pension": pension,
    }
    simulation = simulate([carer] * 4, year)
    for variable in ("carers_allowance", "carer_support_payment"):
        assert not simulation.calculate(variable, year).any()


def test_a_small_award_comes_off_a_carer_benefit_once():
    carer = {"age": 50, "care_hours": 40, "carers_allowance_reported": 1}
    reform = {"gov.dwp.sda.maximum": {"2026": 20}}
    simulation = simulate([{**carer, "sda_reported": 1}] * 4, 2026, reform=reform)
    paid = simulation.calculate("carers_allowance", 2026) + simulation.calculate(
        "carer_support_payment", 2026
    )
    assert list(paid) == pytest.approx([(86.45 - 20) * 52] * 4, abs=0.02)
    entered = simulate([{**carer, "sda": 2_000}], 2026)
    assert entered.calculate("carers_allowance", 2026)[0] == pytest.approx(
        86.45 * 52 - 2_000, abs=0.02
    )


CARER_ON_SDA = {"age": 50, "care_hours": 40, "sda_reported": 1}


def carer_benefits(people, year=2026, reform=None):
    simulation = simulate(people, year, reform)
    return list(
        simulation.calculate("carers_allowance", year)
        + simulation.calculate("carer_support_payment", year)
    )


def test_abolishing_the_allowance_restores_the_carer_benefits():
    # £86.45 x 52 = £4,495.40.
    people = [CARER_ON_SDA] * 4 + [{**CARER_ON_SDA, "maternity_allowance": 1_000}] * 4
    assert carer_benefits(people) == [0] * 8

    class abolish(Reform):
        def apply(self):
            self.neutralize_variable("sda")

    assert carer_benefits(people, reform=abolish) == pytest.approx(
        [4_495.40] * 4 + [3_495.40] * 4, abs=0.01
    )


@pytest.mark.parametrize("amount, left", [(0, 4_495.40), (2_000, 2_495.40)])
def test_an_amount_entered_beside_a_report_is_the_one_deducted(amount, left):
    people = [{**CARER_ON_SDA, "sda": amount}] * 4
    assert carer_benefits(people) == pytest.approx([left] * 4, abs=0.01)


def test_two_benefits_that_equal_the_allowance_leave_exactly_nothing():
    # £1,695.88 + £4,510.32 = £119.35 x 52.
    split = {"war_widows_pension": 1_695.88, "maternity_allowance": 4_510.32}
    less = {**split, "maternity_allowance": 4_510.31}
    people = [{"age": 50, "sda_reported": 1, **facts} for facts in (split, less)]
    result = simulate(people, 2026).calculate("sda", 2026)
    assert result[0] == 0
    assert result[1] == pytest.approx(0.01, abs=0.005)


def test_a_reformed_list_can_name_a_familys_benefit():
    path = "gov.dwp.sda.overlapping_benefits"
    simulation = Simulation(
        situation={
            "people": {"p": {"age": {2026: 50}, "sda_reported": {2026: 1}}},
            "benunits": {"b": {"members": ["p"], "child_benefit": {2026: 1_000}}},
            "households": {"h": {"members": ["p"]}},
        },
        reform={path: {"2026": ["child_benefit"]}},
    )
    assert simulation.calculate("sda", 2026)[0] == pytest.approx(5_206.20, abs=0.01)
