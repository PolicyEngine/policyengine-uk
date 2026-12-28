"""Joint tenants who share one adult's Housing Benefit deduction, 2026-27.

HB regs 13D and 74(5), HB (SPC) regs 13D and 55(5). An adult who isn't at work
costs £20.40 a week, and one who earns £605 a week or more £131.45.
"""

import pytest

from policyengine_uk import Simulation

YEAR = 2026
AT_WORK = {"employment_income": 40_000, "hours_worked": 1_900}


def tenant(**inputs):
    return {
        "age": 75,
        "is_household_head": False,
        "is_claimant_or_partner": True,
        "is_liable_for_household_rent": True,
        **inputs,
    }


def adult(**inputs):
    return tenant(age=30, is_liable_for_household_rent=False, **inputs)


def home(families, **household):
    """Each family is a list of people and the family's own inputs."""

    def dated(values):
        return {key: {YEAR: value} for key, value in values.items()}

    people, benunits = {}, {}
    for f, (members, inputs) in enumerate(families):
        names = [f"person_{f}_{i}" for i in range(len(members))]
        people.update({name: dated(p) for name, p in zip(names, members)})
        benunits[f"family_{f}"] = {"members": names, **dated(inputs)}
    people["person_0_0"]["is_household_head"] = {YEAR: True}
    household = {
        "rent": sum(inputs.get("benunit_rent", 0) for _, inputs in families),
        "tenure_type": "RENT_FROM_COUNCIL",
        **household,
    }
    return Simulation(
        situation={
            "people": people,
            "benunits": benunits,
            "households": {"home": {"members": list(people), **dated(household)}},
        }
    )


def amounts(sim, variable, tenants):
    return pytest.approx(sim.calculate(variable, YEAR)[:tenants], abs=0.01)


def test_private_rents_capped_by_local_housing_allowance():
    sim = home(
        [
            ([tenant()], {"benunit_rent": 8_000}),
            ([tenant()], {"benunit_rent": 16_000}),
            ([adult()], {}),
        ],
        tenure_type="RENT_PRIVATELY",
        brma="MAIDSTONE",
    )
    # £20.40 × 1/3 = £6.80 and £20.40 × 2/3 = £13.60 a week.
    assert [353.60, 707.20] == amounts(sim, "housing_benefit_non_dep_deductions", 2)
    # Two bedrooms in Maidstone: £208.27 a week, £10,830.04 a year. The first
    # rent is below that. The second is capped before the deduction.
    assert [7_646.40, 10_122.84] == amounts(sim, "housing_benefit", 2)


@pytest.mark.parametrize(
    "residence, deductions, awards",
    [
        # £131.45 × 119/120 = £130.35 and £131.45 × 1/120 = £1.10 a week.
        (None, [6_778.20, 57.20], [5_121.80, 42.80]),
        ("HOUSEHOLD_HEAD_FAMILY", [6_835.40, 0], [5_064.60, 100]),
        ("OTHER_JOINT_OCCUPIERS", [0, 6_835.40], [11_900, 0]),
    ],
)
def test_adult_at_work_by_residence(residence, deductions, awards):
    inputs = {}
    if residence:
        inputs["non_dependant_normally_resides_with"] = residence
    sim = home(
        [
            ([tenant()], {"benunit_rent": 11_900}),
            ([tenant()], {"benunit_rent": 100}),
            ([adult(**AT_WORK)], inputs),
        ]
    )
    assert deductions == amounts(sim, "housing_benefit_non_dep_deductions", 2)
    assert awards == amounts(sim, "housing_benefit", 2)


@pytest.mark.parametrize("own_rents", [False, True])
def test_a_couple_bears_the_same_however_they_divide_their_rent(own_rents):
    first, second, other = tenant(), tenant(), tenant()
    if own_rents:
        for person, rent in ((first, 4_000), (second, 7_900), (other, 100)):
            person["personal_rent"] = rent
    sim = home(
        [
            ([first, second], {"benunit_rent": 11_900}),
            ([other], {"benunit_rent": 100}),
            ([adult()], {}),
        ]
    )
    # One claim covers both partners: £20.40 × 119/120 = £20.23 a week.
    assert [1_051.96, 8.84] == amounts(sim, "housing_benefit_non_dep_deductions", 2)


def test_two_single_adults_are_two_families():
    sim = home(
        [
            ([tenant()], {"benunit_rent": 4_000}),
            ([tenant(age=30)], {"benunit_rent": 7_900}),
            ([tenant()], {"benunit_rent": 100}),
            ([adult()], {}),
        ]
    )
    # £6.80, £13.43 and £0.17 a week.
    assert [353.60, 698.36, 8.84] == amounts(
        sim, "housing_benefit_non_dep_deductions", 3
    )


@pytest.mark.parametrize(
    "work, starts, deductions, apart",
    [
        # £20.40 a week: a half and a half for 26 weeks, then nothing and all.
        ({}, (6_000, 0), [265.20, 795.60], 0),
        # £131.45 a week: a third for 26 weeks, then a sixth. Reg 74(5) rounds
        # each week's part to a penny: £43.82 and £21.91 come to £1,708.98, and a
        # quarter all year, £32.86, to £1,708.72.
        (AT_WORK, (4_000, 2_000), [1_708.72, 5_126.68], 0.26),
    ],
)
def test_shares_that_change_under_one_bill_need_no_second_calculation(
    work, starts, deductions, apart
):
    def result(first, second):
        sim = home(
            [
                ([tenant()], {"benunit_rent": first}),
                ([tenant()], {"benunit_rent": second}),
                ([adult(**work)], {}),
            ]
        )
        return (
            sim.calculate("housing_benefit_non_dep_deductions", YEAR)[:2],
            sim.calculate("housing_benefit", YEAR)[:2],
        )

    # Two yearly rents of 26 weeks each, out of a bill of £12,000 all year.
    halves = [result(start, 12_000 - start) for start in starts]
    year = result(sum(starts) / 2, 12_000 - sum(starts) / 2)
    for whole, first_half, second_half in zip(year, *halves):
        assert whole == pytest.approx((first_half + second_half) / 2, abs=apart + 0.01)
    assert year[0] == pytest.approx(deductions, abs=0.01)
