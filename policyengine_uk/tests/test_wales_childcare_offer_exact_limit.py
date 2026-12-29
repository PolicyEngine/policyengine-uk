"""Childcare Offer for Wales limits when storage preserves individual pennies.

The model tests each parent's gross income against £100,000 a year, and their
pay and profit against 16 hours a week at the minimum wage. Pay of £75,516.70, a
pension of £19,529.60 and interest of £4,953.70 are exactly £100,000, but added
as stored 32-bit numbers they come to £100,000.0078, so this parent was refused
where one with £100,000 of pay was not.

Split amounts are compared with the same total in one input. Award tests use
the model’s inclusive cap. From £131,072 in magnitude a stored input can
represent more than one penny, so the original comparison can still err.
"""

import numpy as np
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation

CONDITION = "wales_childcare_offer_parent_condition"
INCOMES = ("employment_income", "private_pension_income", "savings_interest_income")
# Benefits count as income, so these parents get none.
NO_CHILD_BENEFIT = {"child_benefit": 0, "would_claim_uc": False}
CHILD = {"age": 3}
PENNY_EITHER_SIDE = (-1, 0, 1)


def simulate(year, families, reform=None):
    """Separate households in one simulation. A family is its members' inputs,
    its benefit unit's and, if it isn't Wales, its region."""
    people, benunits, households = {}, {}, {}

    def dated(inputs):
        return {key: {year: value} for key, value in inputs.items()}

    for number, (members, benunit, *region) in enumerate(families):
        names = [f"person_{number}_{place}" for place in range(len(members))]
        for name, member in zip(names, members):
            people[name] = dated({"age": 40, **member})
        benunits[f"benunit_{number}"] = {"members": names, **dated(benunit)}
        households[f"household_{number}"] = {
            "members": names,
            **dated({"region": region[0] if region else "WALES"}),
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )


def parent(incomes):
    """A lone parent with these incomes and no benefits."""
    return [incomes, CHILD], NO_CHILD_BENEFIT


def assert_split_as_undivided(year, undivided, split, reform=None):
    """Each family in ``split[i]`` gets the answer that ``undivided[i]`` gets.

    The undivided families don't all get the same one, so a limit lies among
    them."""
    families = undivided + [family for group in split for family in group]
    simulation = simulate(year, families, reform)
    answers = np.asarray(simulation.calculate(CONDITION, year))
    starts = np.cumsum([0] + [len(family[0]) for family in families[:-1]])
    first = answers[starts]
    expected = first[: len(undivided)]
    assert expected.any() and not expected.all()
    found = first[len(undivided) :]
    np.testing.assert_array_equal(found, np.repeat(expected, [len(g) for g in split]))


def splits(pence, count=60):
    """An amount in pence split over three inputs in fixed ways, with at least a
    fifth of it in the first, which is more than the least pay."""
    for step in range(1, count + 1):
        first = pence * (step * 37 % 101) // 101
        second = (pence - first) * (step * 53 % 97) // 97
        if first >= pence // 5:
            yield first, second, pence - first - second


def incomes_of(split, names=INCOMES):
    return dict(zip(names, (part / 100 for part in split)))


def three_incomes(pence, known=()):
    known = [split for split in known if sum(split) == pence]
    return [incomes_of(split) for split in known + [*splits(pence)]]


def with_statutory_pay(pence):
    """An amount in pence as pay, sick pay and maternity pay. Statutory pay is a
    sum of its own: £73.74 + £15,722.53 is stored as £15,796.2705."""
    names = ("employment_income", "statutory_sick_pay", "statutory_maternity_pay")
    for step in range(100):
        sick_pay = 73_74 + step * 7_919 % 500_000
        maternity_pay = 15_722_53 - step * 104_729 % 1_500_000
        yield incomes_of(
            (pence - sick_pay - maternity_pay, sick_pay, maternity_pay), names
        )


# Splits that main puts on the other side from the same amount in one input.
KNOWN = (
    (75_516_70, 19_529_60, 4_953_70),
    (73_850_38, 12_428_81, 13_720_81),
    (82_323_20, 14_983_60, 2_693_20),
    (87_242_98, 8_048_23, 4_708_80),
    (69_482_87, 5_306_69, 25_210_45),
    (81_968_41, 7_232_08, 10_799_52),
)


@pytest.mark.parametrize("year", [2019, 2026])
def test_a_split_income_gets_the_answer_of_an_undivided_one(year):
    totals = [100_000_00 + penny for penny in PENNY_EITHER_SIDE]
    assert_split_as_undivided(
        year,
        [parent({"employment_income": total / 100}) for total in totals],
        [
            [
                parent(incomes)
                for incomes in [
                    *three_incomes(total, KNOWN),
                    *with_statutory_pay(total),
                ]
            ]
            for total in totals
        ],
    )


def test_a_share_of_child_benefit_and_a_loss_count_to_the_penny():
    # Child Benefit of £1,406.60 (£27.05 x 52) is £703.30 for each of a couple,
    # so £99,296.70 of other income makes £100,000. So does pay of £110,000.55
    # with a loss of £10,000.55 for a parent without it.
    partner = {"employment_income": 20_000}
    child_benefit = {"child_benefit": 1_406.60, "would_claim_uc": False}
    undivided, split = [], []
    for penny in PENNY_EITHER_SIDE:
        undivided.append(parent({"employment_income": (100_000_00 + penny) / 100}))
        loss = {
            "employment_income": (110_000_55 + penny) / 100,
            "self_employment_income": -10_000.55,
        }
        couples = [
            ([incomes, partner, CHILD], child_benefit)
            for incomes in three_incomes(99_296_70 + penny)
        ]
        split.append([parent(loss)] + couples)
    assert_split_as_undivided(2026, undivided, split)


@pytest.mark.parametrize(
    "year, minimum_wage_pence, known",
    [
        (2020, 872, (7_069_78, 185_26)),
        (2023, 1042, (2_053_02, 6_616_42)),
        (2024, 1144, (268_06, 9_250_02)),
    ],
)
def test_pay_and_profit_count_together_to_the_penny(year, minimum_wage_pence, known):
    # 16 hours a week at the minimum wage for 52 weeks.
    least = minimum_wage_pence * 16 * 52
    assert sum(known) == least
    names = ("employment_income", "self_employment_income")
    undivided, split = [], []
    for penny in PENNY_EITHER_SIDE:
        total = least + penny
        parts = [(total - profit, profit) for profit in range(0, total, total // 50)]
        undivided.append(parent({"employment_income": total / 100}))
        split.append(
            [parent(incomes_of(part, names)) for part in parts + [known] * (penny == 0)]
        )
    assert_split_as_undivided(year, undivided, split)


def test_large_losses_leave_the_minimum_where_it_is():
    """Pay set against a loss of £57,000 to £122,000, a penny either side of the
    minimum of £10.42 x 16 x 52 = £8,669.44. Added in 32 bits, main refuses some
    who earn exactly that; rounding such a sum lets in some a penny short."""
    least = 8_669_44
    known = {
        -1: ((78_611_09, -69_941_66),),
        0: ((78_611_10, -69_941_66),),
        1: (),
    }
    names = ("employment_income", "self_employment_income")
    undivided, split = [], []
    for penny in PENNY_EITHER_SIDE:
        total = least + penny
        undivided.append(parent({"employment_income": total / 100}))
        losses = [57_000_00 + step * 40_609 for step in range(160)]
        parts = [*known[penny], *((total + loss, -loss) for loss in losses)]
        split.append([parent(incomes_of(part, names)) for part in parts])
    assert_split_as_undivided(2023, undivided, split)


def test_a_larger_amount_keeps_the_answer_of_main():
    """From £131,072 a stored amount can stand for two pennies, so nothing done
    with it finds the right side by a penny. A pound either side is safe, and
    £99,245.84 with a loss of £90,576.41 is a penny short."""
    names = ("employment_income", "self_employment_income")
    parts = [
        (99_245_84, -90_576_41),
        (208_668_44, -200_000_00),
        (208_670_44, -200_000_00),
        # Less than half a penny short in one amount.
        (8_669_43.6, 0),
    ]
    families = [parent(incomes_of(part, names)) for part in parts]
    answers = np.asarray(simulate(2023, families).calculate(CONDITION, 2023))
    np.testing.assert_array_equal(answers[::2], [False, False, True, False])


def test_a_reformed_limit_is_met_to_the_penny():
    reform = Reform.from_dict(
        {
            "gov.welsh_government.childcare_offer.income.limit": {
                "2026-01-01.2027-12-31": 80_000
            }
        },
        country_id="uk",
    )
    totals = [80_000_00 + penny for penny in PENNY_EITHER_SIDE]
    assert_split_as_undivided(
        2026,
        [parent({"employment_income": total / 100}) for total in totals],
        [[parent(incomes) for incomes in three_incomes(total)] for total in totals],
        reform,
    )


def test_the_offer_pays_a_split_income_what_it_pays_an_undivided_one():
    known = incomes_of(KNOWN[0])
    regions = ("WALES", "LONDON", "SCOTLAND", "NORTHERN_IRELAND")
    families = [
        (*parent(incomes), region)
        for incomes in ({"employment_income": 100_000}, known)
        for region in regions
    ]
    offer = simulate(2026, families).calculate("wales_childcare_offer", 2026)
    undivided, split = np.asarray(offer).reshape(2, len(regions))
    np.testing.assert_array_equal(split, undivided)
    # A family outside Wales gets none, whatever its income.
    np.testing.assert_array_equal(undivided[1:], 0)


@pytest.mark.parametrize(
    "year, pay, loss, expected",
    [
        (2026, 132_000.13, 32_000.12, 0),
        (2026, 151_831.87, 51_831.87, 1_050 * 6.67),
        (2020, 138_915.01, 38_915.01, 1_050 * 4.50),
    ],
)
def test_large_pay_less_a_loss_at_the_cap(year, pay, loss, expected):
    # The first parent is a penny over. The other two are exactly on the cap.
    family = parent({"employment_income": pay, "self_employment_income": -loss})
    offer = simulate(year, [family]).calculate("wales_childcare_offer", year)
    assert offer[0] == expected


@pytest.mark.parametrize(
    "incomes",
    [
        {"employment_income": 100_000, "savings_interest_income": 0.00395},
        {"employment_income": 99_999, "savings_interest_income": 1.00395},
        {"employment_income": 99_999, "employment_benefits": 1.00395},
        {
            "employment_income": 99_999,
            "statutory_sick_pay": 1,
            "savings_interest_income": 0.00395,
        },
    ],
)
def test_fraction_above_the_cap_excludes_parent(incomes):
    offer = simulate(2026, [parent(incomes)]).calculate("wales_childcare_offer", 2026)
    assert offer[0] == 0


@pytest.mark.parametrize(
    "year, parents, children, pay, rate",
    [
        (2024, 1, 1, 98_668.80, 5),
        (2024, 2, 1, 99_334.40, 5),
        (2024, 2, 4, 98_012.30, 5),
        (2023, 2, 4, 98_135.80, 5),
        (2020, 2, 3, 98_727.30, 4.50),
    ],
)
def test_calculated_child_benefit_at_cap(year, parents, children, pay, rate):
    # Pay plus the parent's share of 52 weeks of Child Benefit is £100,000.
    # Only the three-year-old qualifies for the Offer.
    members = [{"employment_income": pay}]
    if parents == 2:
        members.append({"employment_income": 20_000})
    members.extend([CHILD] + [{"age": 8}] * (children - 1))
    family = (members, {"would_claim_child_benefit": True, "would_claim_uc": False})
    offer = simulate(year, [family]).calculate("wales_childcare_offer", year)
    assert offer[0] == 1_050 * rate


@pytest.mark.parametrize(
    "incomes",
    [
        {
            "employment_income": 85_822.69,
            "esa_contrib_reported": 6_348.27,
            "widowed_parents_allowance": 7_829.04,
        },
        {
            "employment_income": 92_392.95,
            "pension_contributions_via_salary_sacrifice": 6_247.47,
            "pension_contributions_via_bonus_sacrifice": 1_359.58,
        },
    ],
)
def test_calculated_personal_income_at_cap(incomes):
    offer = simulate(2026, [parent(incomes)]).calculate("wales_childcare_offer", 2026)
    assert offer[0] == 1_050 * 6.67


@pytest.mark.parametrize(
    "source",
    [
        "child_benefit",
        "social_security_income",
        "pension_contributions_via_salary_sacrifice_from_pay",
    ],
)
def test_supplied_fraction_in_a_normally_calculated_total(source):
    # The same float32 as calculated Child Benefit in 2024, but entered
    # explicitly. The extra fraction puts this parent over the limit.
    incomes = {"employment_income": 98_668.80}
    benefits = NO_CHILD_BENEFIT.copy()
    inputs = benefits if source == "child_benefit" else incomes
    inputs[source] = 1_331.2001
    family = ([incomes, CHILD], benefits)
    offer = simulate(2024, [family]).calculate("wales_childcare_offer", 2024)
    assert offer[0] == 0


@pytest.mark.parametrize(
    "year, pay, award, pip, dla",
    [
        (2021, 92_088.20, 4_725, ("ENHANCED", "ENHANCED"), ("HIGHER", "HIGHER")),
        (2025, 92_150.60, 6_720, ("STANDARD", "ENHANCED"), ("MIDDLE", "HIGHER")),
        (2026, 92_465.20, 7_003.50, ("ENHANCED", "STANDARD"), ("HIGHER", "LOWER")),
    ],
)
def test_calculated_disability_benefit_at_cap(year, pay, award, pip, dla):
    # Both pairs of weekly rates give the same annual total, exactly
    # £100,000 less pay. A penny more pay puts the parent over the cap.
    families = [
        parent({"employment_income": pay + extra, **categories})
        for categories in (
            {"pip_dl_category": pip[0], "pip_m_category": pip[1]},
            {"dla_sc_category": dla[0], "dla_m_category": dla[1]},
        )
        for extra in (0, 0.01)
    ]
    offers = simulate(year, families).calculate("wales_childcare_offer", year)
    np.testing.assert_array_equal(offers, [award, 0, award, 0])


@pytest.mark.parametrize("neutralize", [False, True])
def test_reformed_employment_benefits_override_components(neutralize):
    from policyengine_uk.model_api import Person, Variable, YEAR

    class employment_benefits(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "Reformed employment benefits"

        def formula(person, period, parameters):
            return person("statutory_sick_pay", period) / 5

    class ReformPay(Reform):
        def apply(self):
            if neutralize:
                self.neutralize_variable("employment_benefits")
            else:
                self.replace_variable(employment_benefits)

    family = parent({"employment_income": 99_000, "statutory_sick_pay": 5_000})
    offer = simulate(2026, [family], ReformPay).calculate("wales_childcare_offer", 2026)
    assert offer[0] == 7_003.50
