"""Working parent hours for children placed with foster parents in England."""

import itertools

import numpy as np
import pytest
from policyengine_core.reforms import Reform
from policyengine_core.variables import Variable

from policyengine_uk import Simulation


def family(
    year=2026,
    income=30_000,
    partner=None,
    sibling=False,
    region="LONDON",
    agreed=True,
    born=None,
    limited_capability=False,
    carer_age=38,
    partner_agreed=False,
    sibling_born=None,
    claims=None,
):
    people = {
        "carer": {"age": carer_age, "employment_income": income, "is_parent": True},
        "child": {
            "age": 3,
            "date_of_birth": (year - 3) * 10000 + 115,
            "is_looked_after_by_local_authority": True,
        },
    }
    if born is not None:
        people["child"].update(
            age=year - born // 10000 - (born % 10000 > 1006), date_of_birth=born
        )
    if agreed is not None:
        people["carer"]["is_foster_parent"] = True
        people["child"]["foster_child_work_agreed_for_free_hours"] = agreed
    if partner is not None:
        people["partner"] = {
            "age": 35 if carer_age == 38 else 38,
            "employment_income": partner,
            "is_parent": True,
            "is_foster_parent": partner_agreed,
        }
        if limited_capability:
            people["partner"]["uc_limited_capability_for_WRA"] = True
    if sibling:
        people["own"] = {"age": 3, "date_of_birth": (year - 3) * 10000 + 120}
    if sibling_born:
        people["own"] = {
            "age": year - sibling_born // 10000,
            "date_of_birth": sibling_born,
        }
    members = list(people)
    sim = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {"family": {"members": members, **(claims or {})}},
            "households": {"home": {"members": members, "region": {year: region}}},
        }
    )
    return lambda variable: sim.calculate(variable, year)


@pytest.mark.parametrize("year,rate,hours", [(2024, 8.28, 15), (2026, 8.90, 30)])
@pytest.mark.parametrize("claim", [True, False])
def test_targeted_hours_first_for_foster_child_only(year, rate, hours, claim):
    born = (year - 2) * 10000 + 115
    calculate = family(
        year=year,
        income=60_000,
        born=born,
        sibling_born=born,
        claims={"would_claim_targeted_childcare": {year: claim}},
    )
    base = 15 * 38 * rate
    total = hours * 38 * rate
    assert calculate("targeted_childcare_entitlement") == pytest.approx([0, base, 0])
    assert calculate("extended_childcare_entitlement_per_child") == pytest.approx(
        [0, total - base, total]
    )


def test_foster_child_of_three_2026():
    calculate = family()
    assert not calculate("tax_free_childcare_qualifying_child")[1]
    assert calculate("universal_childcare_entitlement")[1] == pytest.approx(3767.70)
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(3767.70)
    assert calculate("extended_childcare_entitlement_total_per_child")[
        1
    ] == pytest.approx(7535.40)


@pytest.mark.parametrize("agreed", [False, None])
def test_without_confirmation(agreed):
    assert family(agreed=agreed)("extended_childcare_entitlement")[0] == 0


@pytest.mark.parametrize("year, terms", [(2017, 0), (2018, 2), (2019, 3)])
def test_first_foster_terms(year, terms):
    # 31 August 2018 commencement. The model uses the earliest rate (£5.88).
    calculate = family(year=year, income=1_000)
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(
        5.88 * 38 * 15 * terms / 3
    )
    assert calculate("extended_childcare_entitlement_total_per_child")[
        1
    ] == pytest.approx(5.88 * 38 * 30 * terms / 3)


@pytest.mark.parametrize(
    "income, partner, eligible",
    [
        (100_000, None, True),
        (100_001, None, False),
        (1_000, 30_000, True),
        (30_000, 1_000, False),
        (1_000, 100_001, False),
    ],
)
def test_income_conditions(income, partner, eligible):
    calculate = family(income=income, partner=partner)
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(
        3767.70 if eligible else 0
    )


@pytest.mark.parametrize(
    "year, income, rate, own",
    [
        (2019, 1_000, 5.88, 0),
        (2019, 30_000, 5.88, 3351.60),
        (2023, 1_000, 5.88, 3351.60),
        (2026, 1_000, 6.61, 3767.70),
        (2026, 30_000, 6.61, 3767.70),
    ],
)
def test_own_child_minimum_income(year, income, rate, own):
    calculate = family(year=year, income=income, sibling=True)
    assert calculate("extended_childcare_entitlement_per_child") == pytest.approx(
        [0, rate * 38 * 15, own]
    )


@pytest.mark.parametrize("carer_age", [35, 38])
@pytest.mark.parametrize(
    "income, partner, partner_agreed, expected",
    [
        (1_000, 30_000, False, 3767.70),
        (30_000, 1_000, False, 0),
        (1_000, 30_000, True, 3767.70),
        (30_000, 1_000, True, 3767.70),
        (1_000, 100_001, True, 0),
        (100_001, 1_000, True, 0),
    ],
)
def test_foster_couples(carer_age, income, partner, partner_agreed, expected):
    calculate = family(
        income=income,
        partner=partner,
        carer_age=carer_age,
        partner_agreed=partner_agreed,
    )
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(expected)


@pytest.mark.parametrize("region", ["SCOTLAND", "WALES"])
def test_outside_england(region):
    assert family(region=region)("extended_childcare_entitlement")[0] == 0


@pytest.mark.parametrize("born, terms", [(20150501, 2), (20140115, 0)])
def test_commencement_intersects_birthday_and_school(born, terms):
    calculate = family(year=2018, born=born)
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(
        5.88 * 38 * 15 * terms / 3
    )


@pytest.mark.parametrize("claim,terms", [(False, 2), (True, 3)])
def test_universal_allocation_at_foster_commencement(claim, terms):
    calculate = family(
        year=2018, claims={"would_claim_universal_childcare": {2018: claim}}
    )
    term = 5.88 * 38 * 15 / 3
    assert calculate("universal_childcare_entitlement")[1] == pytest.approx(
        terms * term
    )
    assert calculate("extended_childcare_entitlement_per_child")[1] == pytest.approx(
        2 * term
    )


@pytest.mark.parametrize("income,terms", [(1000, 0), (30000, 1)])
def test_january_2023_without_foster_waiver(income, terms):
    calculate = family(year=2022, born=20191215, income=income)
    assert calculate("extended_childcare_entitlement_qualifying_child")[1] == bool(
        terms
    )
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(
        5.88 * 38 * 15 * terms / 3
    )


def test_full_year_under_two():
    calculate = family(born=20250615, income=1_000)
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(
        12.04 * 38 * 30
    )


@pytest.mark.parametrize("year, expected", [(2019, 0), (2026, 3767.70)])
def test_partner_with_limited_capability(year, expected):
    # Reg 15(4) replaces the income condition. The earlier reg 9 only
    # deemed the partner to be in work, so the limit still applied.
    calculate = family(
        year=year, income=1_000, partner=100_001, limited_capability=True
    )
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(expected)


ANSWER = "foster_parent_work_agreed_for_free_hours"
FOSTER_PARENT = {"is_foster_parent": True}
ON_LEAVE = {"tax_free_childcare_qualifying_temporary_absence": True}
UNABLE = {"uc_limited_capability_for_WRA": True}
FOSTERED = {
    "is_looked_after_by_local_authority": True,
    "foster_child_work_agreed_for_free_hours": True,
}


def adult(pay, *facts):
    inputs = {"age": 35, "employment_income": pay, "is_parent": True}
    for fact in facts:
        inputs.update(fact)
    return inputs


def three(year, *facts):
    """Turned 3 in January, so old enough for all three terms."""
    inputs = {"age": 3, "date_of_birth": (year - 3) * 10_000 + 115}
    for fact in facts:
        inputs.update(fact)
    return inputs


def baby(*facts):
    """Born in November 2025, so old enough for the autumn and spring terms."""
    inputs = {"age": 0, "date_of_birth": 20251115}
    for fact in facts:
        inputs.update(fact)
    return inputs


def award(year, *families, reform=None, stored=None):
    """The working parent hours of each person, family by family. Each family
    has its own London home, and all are in one simulation. ``stored`` holds
    values that are set after the simulation is built."""
    people, benunits, households = {}, {}, {}
    for f, family_members in enumerate(families):
        members = [f"p{f}_{i}" for i in range(len(family_members))]
        for name, inputs in zip(members, family_members):
            people[name] = {key: {year: value} for key, value in inputs.items()}
        benunits[f"b{f}"] = {"members": members}
        households[f"h{f}"] = {"members": members, "region": {year: "LONDON"}}
    sim = Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform=reform,
    )
    for name, amounts in (stored or {}).items():
        sim.set_input(name, year, amounts)
    values = iter(sim.calculate("extended_childcare_entitlement_per_child", year))
    return [[round(float(next(values)), 2) for _ in members] for members in families]


# £12.04 x 38 x 30 for two terms of the three.
BABY_AWARD = 9_150.40
# £5.88, or £6.61 in 2026-27, x 38 x 15.
THREE_AWARD = {2019: 3_351.60, 2022: 3_351.60, 2023: 3_351.60, 2026: 3_767.70}


def test_approval_is_specific_to_the_placement():
    younger = {
        "age": 1,
        "date_of_birth": 20250615,
        "is_looked_after_by_local_authority": True,
    }
    carer = adult(30_000, FOSTER_PARENT)
    older = three(2026, FOSTERED)
    assert award(
        2026,
        [carer, older, younger],
        [carer, older, {**younger, **FOSTERED}],
    ) == [[0, 3767.70, 0], [0, 3767.70, 13725.60]]


def test_leave_default_without_agreement():
    assert family(agreed=None, born=20251115)("is_child_parental_leave_is_for")[1]


def test_foster_parent_on_leave_keeps_the_waiver():
    # SI 2022/1134 reg 16(3)(a)(i) is for the person, whatever leave they are
    # on. Reg 16(3)(b), on leave for the child itself, is a separate route.
    earner, fostered = adult(30_000), three(2026, FOSTERED)
    mother = adult(8_000, FOSTER_PARENT)
    on_leave = adult(8_000, FOSTER_PARENT, ON_LEAVE)
    lone = adult(1_000, FOSTER_PARENT, ON_LEAVE)
    cause = {"is_child_parental_leave_is_for": True}
    assert award(
        2026,
        [earner, mother, baby(), fostered],
        [earner, on_leave, baby(), fostered],
        [earner, on_leave, baby(FOSTERED)],
        [lone, three(2026, cause), fostered],
    ) == [
        [0, 0, BABY_AWARD, 3_767.70],
        [0, 0, BABY_AWARD, 3_767.70],
        [0, 0, BABY_AWARD],
        [0, 3_767.70, 3_767.70],
    ]


@pytest.mark.parametrize("year, own", [(2019, 0), (2022, 0), (2023, 3_351.60)])
def test_leave_for_an_adopted_child_by_year(year, own):
    # Before December 2022 SI 2016/1257 reg 8(4) limits the leave for an own
    # child just adopted. Reg 8(2A), for the foster child, has no such limit.
    lone = adult(1_000, FOSTER_PARENT, ON_LEAVE)
    cause = {"is_child_parental_leave_is_for": True}
    full = THREE_AWARD[year]
    assert award(
        year,
        [lone, three(year, cause), three(year, FOSTERED)],
        [lone, three(year, FOSTERED, cause)],
    ) == [[0, own, full], [0, full]]


def test_partner_on_leave_for_their_own_baby():
    # The partner does not foster. Their leave for their own baby waives the
    # minimum for the foster baby, but not for their own (reg 16(3)(b)).
    foster_parent = adult(30_000, FOSTER_PARENT)
    partner = adult(0, ON_LEAVE)
    assert award(2026, [foster_parent, partner, baby(FOSTERED), baby()]) == [
        [0, 0, BABY_AWARD, 0]
    ]


@pytest.mark.parametrize(
    "year, pay, eligible",
    [
        (2019, 100_000, True),
        (2019, 100_001, False),
        (2022, 100_000, True),
        (2022, 100_001, False),
        (2023, 100_001, True),
        (2026, 100_000, True),
        (2026, 100_001, True),
    ],
)
def test_foster_parent_with_limited_capability(year, pay, eligible):
    # Beside a working partner, SI 2022/1134 reg 14(4) sets no income limit.
    # SI 2016/1257 regs 4(5) and 4A(10) did.
    full = THREE_AWARD[year] if eligible else 0
    children = [three(year), three(year, FOSTERED)]
    assert award(
        year,
        [adult(pay, UNABLE, FOSTER_PARENT), adult(30_000), *children],
        [adult(pay, UNABLE), adult(30_000), *children],
        [adult(100_001, UNABLE, FOSTER_PARENT), adult(1_000), *children],
        [adult(100_001, UNABLE, FOSTER_PARENT), *children],
    ) == [[0, 0, full, full], [0, 0, full, 0], [0] * 4, [0] * 3]


@pytest.mark.parametrize("year, eligible", [(2022, False), (2023, True)])
def test_working_partner_with_a_listed_benefit(year, eligible):
    # Until December 2022 a working partner on Carer's Allowance did not count
    # for the other's exception (SI 2016/1257 reg 9(3)).
    unable = adult(0, UNABLE, FOSTER_PARENT)
    partner = adult(30_000, {"receives_carers_allowance": True})
    full = THREE_AWARD[year] if eligible else 0
    assert award(year, [unable, partner, three(year, FOSTERED)]) == [[0, 0, full]]


def test_foster_parent_trading_loss_with_and_without_work():
    # A loss alone does not show that work outside fostering continues.
    children = [three(2026), three(2026, FOSTERED)]
    loss = {"trading_loss": 500}
    working = {**loss, "hours_worked": 300}
    results = award(
        2026,
        [adult(0, FOSTER_PARENT, loss), *children],
        [adult(0, FOSTER_PARENT, working), *children],
        [adult(500, FOSTER_PARENT, working), *children],
    )
    # The placement alone gives the own child 15 x 38 x £6.61.
    assert results[0] == pytest.approx([0, 3767.70, 0], abs=0.01)
    for result in results[1:]:
        assert result == pytest.approx([0, 3767.70, 3767.70], abs=0.01)


def test_foster_parent_needs_outside_work():
    # Regs 16(1) and 17(1) are for employees and the self-employed.
    children = [three(2026), three(2026, FOSTERED)]
    trader = {"self_employment_income": -500}
    families = [
        ([adult(0, FOSTER_PARENT)], False),
        ([adult(1, FOSTER_PARENT)], True),
        ([adult(0, FOSTER_PARENT, trader)], True),
        ([adult(500, FOSTER_PARENT, trader)], True),
        ([adult(0, FOSTER_PARENT, ON_LEAVE)], True),
        ([adult(0, FOSTER_PARENT, UNABLE)], False),
        ([adult(0, FOSTER_PARENT, UNABLE), adult(30_000)], True),
        ([adult(0, FOSTER_PARENT), adult(30_000)], False),
    ]
    results = award(2026, *[adults + children for adults, _ in families])
    # Only the placed child needs outside work for the 15 x 38 x £6.61.
    for result, (_, eligible) in zip(results, families):
        assert result[-2:] == pytest.approx(
            [3767.70, 3767.70 if eligible else 0], abs=0.01
        )


def test_foster_parent_has_a_child_placed():
    # Reg 8. The foster child can be older, but a child is under 18.
    low_paid, earner = adult(1_000, FOSTER_PARENT), adult(30_000, FOSTER_PARENT)
    assert award(
        2026,
        [low_paid, three(2026)],
        [earner, three(2026)],
        [low_paid, three(2026), {"age": 17, **FOSTERED}],
        [low_paid, three(2026), {"age": 18, **FOSTERED}],
    ) == [[0, 0], [0, 3_767.70], [0, 3_767.70, 0], [0, 0, 0]]


@pytest.mark.parametrize("year", [2017, 2018, 2019, 2022, 2023, 2024, 2026])
def test_the_input_never_takes_hours_away(year):
    """Every couple of these adults, with an own child and a foster child, where
    the input is set for neither, one or both. Own children gain nothing before
    2023-24, and no child loses."""
    states = [
        adult(pay, *facts)
        for pay in (0, 1_000, 30_000, 100_001)
        for facts in ((), (ON_LEAVE,), (UNABLE,), (ON_LEAVE, UNABLE))
    ]
    cause = {"is_child_parental_leave_is_for": True}
    couples = [
        (first, second, own)
        for first, second in itertools.product(states, repeat=2)
        for own in (three(year), three(year, cause))
    ]

    def own_and_foster(first_facts, second_facts):
        result = award(
            year,
            *[
                [
                    {**first, **first_facts},
                    {**second, **second_facts},
                    own,
                    three(year, FOSTERED),
                ]
                for first, second, own in couples
            ],
        )
        return np.array([family_result[2:] for family_result in result])

    without = own_and_foster({}, {})
    assert (without[:, 0] > 0).any()
    assert (without[:, 1] == 0).all()
    for facts in ((FOSTER_PARENT, {}), (FOSTER_PARENT, FOSTER_PARENT)):
        with_input = own_and_foster(*facts)
        assert (with_input >= without).all()
        assert (with_input[:, 0] > without[:, 0]).any() == (year >= 2023)
        assert (with_input[:, 1] > 0).any() == (year >= 2018)


@pytest.mark.parametrize(
    "exception",
    [
        UNABLE,
        {"uc_limited_capability_for_work": True},
        {"receives_carers_allowance": True},
        {"receives_uc_carer_element": True},
        {"receives_limited_capability_for_work_credits": True},
        {"esa_contrib": 500},
        {"incapacity_benefit": 500},
        {"sda": 500},
    ],
)
@pytest.mark.parametrize("year,expected", [(2022, 0), (2023, 5.88 * 38 * 15)])
def test_partner_exception_commencement(year, expected, exception):
    # First eligible in January 2023 or for all three terms from April.
    child = three(year, FOSTERED)
    if year == 2022:
        child["date_of_birth"] = 20190915
    assert award(year, [adult(30_000, FOSTER_PARENT), adult(0, exception), child]) == [
        [0, 0, expected]
    ]


@pytest.mark.parametrize("year,expected", [(2022, 0), (2023, 3351.60)])
def test_partner_income_related_esa_commencement(year, expected):
    calculate = family(
        year=year,
        partner=0,
        born=20190915 if year == 2022 else 20200115,
        claims={"claimant_or_partner_esa_income": {year: 500}},
    )
    assert calculate("extended_childcare_entitlement")[0] == pytest.approx(expected)


def test_partner_exception_preserves_earlier_terms_and_parent_route():
    carer = adult(30_000, FOSTER_PARENT)
    child = three(2022, FOSTERED)
    assert award(
        2022,
        [carer, adult(0, UNABLE), child],
        [adult(0, UNABLE, FOSTER_PARENT), adult(30_000), child],
        [carer, adult(30_000, UNABLE), child],
    ) == [[0, 0, 2234.40], [0, 0, 3351.60], [0, 0, 3351.60]]


@pytest.mark.parametrize("income", [30_000, 60_000])
def test_partner_exception_keeps_two_targeted_terms(income):
    # Turns two in June. Autumn and spring targeted funding is independent.
    calculate = family(
        year=2022, income=income, partner=0, limited_capability=True, born=20200615
    )
    assert calculate("targeted_childcare_entitlement")[1] == pytest.approx(
        8.28 * 15 * 38 * 2 / 3
    )


class TwoWeeksOfMaternityPay(Reform):
    """This branch normally takes statutory maternity pay as an input."""

    def apply(self):
        class statutory_maternity_pay(Variable):
            def formula(person, period, parameters):
                # Each step has 100 parent-child pairs, repeated at each total.
                step = np.arange(person.count) // 200 % 10
                weekly_pay = 1800 + step / 10
                return 2 * 0.9 * weekly_pay * person("is_parent", period)

        self.update_variable(statutory_maternity_pay)


@pytest.mark.parametrize("calculated", [False, True])
@pytest.mark.parametrize("extras", [False, True])
def test_foster_income_pennies(calculated, extras):
    # Reg 14(3)(c)(i): exactly £100,000 qualifies. Each 10p of weekly
    # earnings adds 18p over two weeks. £80 of Gift Aid grosses up to £100.
    families = []
    for excess, step, interest in itertools.product(range(3), range(10), range(100)):
        maternity = 324_000 + 18 * step
        pay = 10_000_000 + excess - maternity - 10_000 - interest
        facts = {"savings_interest_income": (10_000 + interest) / 100}
        if not calculated:
            facts["statutory_maternity_pay"] = maternity / 100
        if extras:
            facts.update(
                company_car_benefit=1_200.17,
                property_income=2_000.13,
                uses_property_allowance=False,
                employee_pension_contributions=700.11,
                gift_aid=80,
            )
            pay -= 120_017 + 200_013 - 70_011 - 10_000
        families.append([adult(pay / 100, FOSTER_PARENT, facts), three(2026, FOSTERED)])
    results = award(
        2026, *families, reform=TwoWeeksOfMaternityPay if calculated else None
    )
    amounts = np.array(results)[:, 1].reshape(3, 1000)
    assert np.count_nonzero(amounts, axis=1).tolist() == [1000, 0, 0]
    assert amounts[0] == pytest.approx([15 * 38 * 6.61] * 1000, abs=0.01)


def test_foster_limit_for_partner_and_overridden_totals():
    child = three(2026, FOSTERED)
    carer = adult(30_000, FOSTER_PARENT)
    # 150,000.01 and .02 have the same float32. Count the higher penny.
    results = award(
        2026,
        [carer, adult(150_000.01, {"employment_expenses": 50_000.02}), child],
        [carer, adult(150_000.01, {"employment_expenses": 50_000.01}), child],
    )
    assert [row[-1] for row in results] == pytest.approx([3767.70, 0], abs=0.01)
    # Entered employment benefits replace the maternity pay inside them.
    results = award(
        2026,
        *[
            [
                adult(
                    96_658.41,
                    FOSTER_PARENT,
                    {
                        "employment_benefits": benefits,
                        "statutory_maternity_pay": 4_000,
                        "savings_interest_income": 100.16,
                    },
                ),
                child,
            ]
            for benefits in (3241.43, 3241.44)
        ],
    )
    assert [row[-1] for row in results] == pytest.approx([3767.70, 0], abs=0.01)


@pytest.mark.parametrize("pay,gift", [(270_000, 136_000), (600_000, 400_000)])
@pytest.mark.parametrize("fosters", [True, False])
def test_own_child_at_limit_where_pennies_share_a_stored_number(pay, gift, fosters):
    # £136,000 of Gift Aid is £170,000 before tax: £270,000 less that is the
    # limit. £270,000.01 is stored as £270,000, so the penny is not known.
    # The foster child then needs the highest penny to be within the limit,
    # and the own child keeps the test of every other working parent.
    children = [three(2026, FOSTERED), three(2026)]
    families = []
    for change in (-1, 0, 1):
        earner = adult(pay + change, {"gift_aid": gift})
        if fosters:
            families.append([{**earner, **FOSTER_PARENT}, *children])
        else:
            families.append([adult(30_000, FOSTER_PARENT), earner, *children])
    results = [row[-2:] for row in award(2026, *families)]
    assert results[0] == pytest.approx([3767.70, 3767.70], abs=0.01)
    assert results[1] == pytest.approx([0, 3767.70], abs=0.01)
    assert results[2] == [0, 0]


def test_higher_penny_of_a_relief_does_not_admit_a_foster_child():
    # £150,000.01 and £150,000.02 of expenses are stored as one number. With
    # £20,000.02 of interest the income is £100,000.01 or £100,000.00.
    children = [three(2026, FOSTERED), three(2026)]
    families = [
        [
            adult(
                130_000,
                FOSTER_PARENT,
                {
                    "company_car_benefit": 100_000,
                    "employment_expenses": 150_000.01,
                    "savings_interest_income": interest,
                },
            ),
            *children,
        ]
        for interest in (20_000, 20_000.01, 20_000.02, 20_000.03)
    ]
    results = award(2026, *families)
    assert [row[1] > 0 for row in results] == [True, True, False, False]
    assert results[0][2] > 0 and results[3][2] == 0


def test_projected_pay_does_not_lower_expected_income():
    child = three(2031, FOSTERED)
    carer = adult(30_000, FOSTER_PARENT)
    assert award(
        2031,
        [adult(100_000, FOSTER_PARENT), child],
        [adult(100_000.01, FOSTER_PARENT), child],
        [carer, adult(100_000.01), child],
        [adult(100_000.01, FOSTER_PARENT, {"adjusted_net_income": 99_999}), child],
    ) == [[0, 4272.44], [0, 0], [0, 0, 0], [0, 4272.44]]


@pytest.mark.parametrize(
    "total",
    [
        "net_income",
        "net_income_before_trade_loss_relief",
        "taxable_employment_income",
        "employment_income",
    ],
)
def test_entered_total_never_had_the_projected_employer_cost(total):
    # Reg 14(3)(c)(i) excludes more than £100,000. From 2029-30 the model takes
    # £160 off £100,000 of pay for employers' costs. An entered total is final.
    children = [three(2030, FOSTERED), three(2030)]
    incomes = (99_999, 99_999.99, 100_000, 100_000.01, 100_001)
    for agreed in (True, False):
        fact = {"foster_parent_work_agreed_for_free_hours": agreed}
        families = [
            [adult(income, FOSTER_PARENT, fact, {total: income}), *children]
            for income in incomes
        ]
        # Entered in a situation, pay is stored before any response. Set
        # afterwards, it is a total like the others.
        stored = total == "employment_income" and {
            total: [pay for income in incomes for pay in (income, 0, 0)]
        }
        results = award(2030, *families, stored=stored)
        for income, (_, foster, own) in zip(incomes, results):
            within = income <= 100_000
            assert own == pytest.approx(4188.25 if within else 0, abs=0.01)
            assert foster == pytest.approx(
                4188.25 if within and agreed else 0, abs=0.01
            )


@pytest.mark.parametrize("pay,eligible", [(100_000, True), (100_000.01, False)])
def test_projected_pay_limit_without_income_override(pay, eligible):
    child = three(2031, FOSTERED)
    assert award(2031, [adult(pay, FOSTER_PARENT), child]) == [
        [0, 4272.44 if eligible else 0]
    ]


@pytest.mark.parametrize(
    "carer,partner,child,full",
    [
        # Hours without pay are voluntary work.
        (adult(0, FOSTER_PARENT, {"hours_worked": 100}), None, 20300615, 0),
        (adult(1000, FOSTER_PARENT), None, 20300615, 15564.35),
        (adult(30000, FOSTER_PARENT), adult(30000), 20301115, 10376.23),
    ],
)
def test_current_paid_work_for_foster_hours(carer, partner, child, full):
    foster = {**FOSTERED, "age": int(child == 20300615), "date_of_birth": child}
    adults = [carer, partner] if partner else [carer]
    families = [
        [
            *adults[:-1],
            {**adults[-1], "foster_parent_work_agreed_for_free_hours": current},
            foster,
        ]
        for current in (False, True)
    ]
    families.append([*adults, foster])
    assert [row[-1] for row in award(2031, *families)] == [0, full, full]


@pytest.mark.parametrize("answer", [None, True, False])
def test_voluntary_hours_are_not_paid_work(answer):
    # Regs 16(1) and 17(1) are for employees and the self-employed.
    said = {} if answer is None else {ANSWER: answer}
    carer = adult(0, FOSTER_PARENT, {"hours_worked": 100}, said)
    child = {"age": 1, "date_of_birth": 20250615, **FOSTERED}
    results = award(
        2026,
        [carer, three(2026, FOSTERED), three(2026)],
        [carer, child, child],
        [carer, adult(30_000), three(2026, FOSTERED), three(2026)],
        [{**carer, "employment_income": 1}, three(2026, FOSTERED), three(2026)],
    )
    # Fostering alone gives the own three-year-old 15 x 38 x £6.61.
    assert results[0] == pytest.approx([0, 0, 3767.70], abs=0.01)
    assert results[1] == [0, 0, 0]
    assert results[2] == pytest.approx([0, 0, 0, 3767.70], abs=0.01)
    # A pound of pay is paid work, unless it had ended.
    paid = 0 if answer is False else 3767.70
    assert results[3] == pytest.approx([0, paid, 3767.70], abs=0.01)


@pytest.mark.parametrize(
    "year,age,born,partner,expected",
    [
        (2023, 3, 20200115, None, 3351.60),
        (2026, 3, 20230115, None, 3767.70),
        (2026, 1, 20250615, adult(30_000), 13725.60),
        (2031, 3, 20280115, None, 4272.44),
    ],
)
def test_ended_job_leaves_own_child_as_it_was(year, age, born, partner, expected):
    # Fostering is itself self-employment without a minimum (regs 17(3)(a) and
    # 16(3)(a)(i)). The foster child needs work outside it (reg 14(3)(d)).
    own = {"age": age, "date_of_birth": born}
    others = [partner] if partner else []
    ended = adult(30_000, FOSTER_PARENT, {ANSWER: False})
    continuing = adult(30_000, FOSTER_PARENT, {ANSWER: True})
    results = award(
        year,
        [ended, *others, three(year, FOSTERED), own],
        [continuing, *others, three(year, FOSTERED), own],
        # The ended job of someone who doesn't foster counts for no child.
        [adult(30_000, FOSTER_PARENT), {**ended, "is_foster_parent": False}]
        + [three(year, FOSTERED), own],
    )
    foster = 4272.44 if year == 2031 else THREE_AWARD[year]
    assert results[0][-2:] == pytest.approx([0, expected], abs=0.01)
    assert results[1][-2:] == pytest.approx([foster, expected], abs=0.01)
    assert results[2] == [0, 0, 0, 0]


def test_no_answer_in_one_family_leaves_another_family_alone():
    # Here the partner's leave is for the own baby, so it waives nothing.
    carer = adult(0, FOSTER_PARENT, UNABLE)
    first = [carer, adult(0, ON_LEAVE, UNABLE), three(2026, FOSTERED), baby()]
    second = [adult(0, FOSTER_PARENT, {ANSWER: False}), three(2026, FOSTERED)]
    assert award(2026, first)[0] == award(2026, first, second)[0]


ONLY_FOSTERING = {
    **FOSTER_PARENT,
    "self_employment_income": 25_000,
    "foster_parent_work_agreed_for_free_hours": False,
}


@pytest.mark.parametrize(
    "year,age,born,expected",
    [
        (2023, 3, 20200115, 3351.60),
        (2026, 3, 20230115, 3767.70),
        (2026, 1, 20250615, 13725.60),
        (2031, 1, 20300615, 15564.35),
    ],
)
def test_fostering_pay_counts_for_own_child(year, age, born, expected):
    own = {"age": age, "date_of_birth": born}
    family = [adult(0, ONLY_FOSTERING), adult(30_000), three(year, FOSTERED), own]
    assert award(year, family)[0] == pytest.approx([0, 0, 0, expected], abs=0.01)


@pytest.mark.parametrize(
    "partner,expected",
    [
        (adult(0, ONLY_FOSTERING), 3767.70),
        (adult(30_000, {"foster_parent_work_agreed_for_free_hours": False}), 0),
        (adult(100_000), 3767.70),
        (adult(100_000.01), 0),
    ],
)
def test_both_adults_must_qualify_for_own_child(partner, expected):
    foster = three(2026, FOSTERED)
    family = [adult(0, ONLY_FOSTERING), partner, foster, foster, three(2026)]
    assert award(2026, family)[0] == pytest.approx([0, 0, 0, 0, expected], abs=0.01)


def test_outside_work_answer_is_local_to_one_family_in_shared_home():
    outside = adult(15_000, FOSTER_PARENT, {"self_employment_income": 25_000})
    people = {
        "a": adult(0, ONLY_FOSTERING),
        "a_foster": three(2026, FOSTERED),
        "a_own": three(2026),
        "b": outside,
        "b_foster": three(2026, FOSTERED),
        "b_own": three(2026),
    }
    sim = Simulation(
        situation={
            "people": {
                name: {key: {2026: value} for key, value in facts.items()}
                for name, facts in people.items()
            },
            "benunits": {
                name: {"members": [name, name + "_foster", name + "_own"]}
                for name in ("a", "b")
            },
            "households": {
                "home": {"members": list(people), "region": {2026: "LONDON"}}
            },
        }
    )
    assert sim.calculate(
        "extended_childcare_entitlement_per_child", 2026
    ) == pytest.approx([0, 0, 3767.70, 0, 3767.70, 3767.70], abs=0.01)


@pytest.mark.parametrize("pay,expected", [(100_000, 4272.44), (100_000.01, 0)])
def test_own_child_limit_includes_fostering_pay(pay, expected):
    # The profit left after qualifying care relief, as the input asks.
    carer = adult(0, ONLY_FOSTERING, {"self_employment_income": pay})
    family = [carer, three(2031, FOSTERED), three(2031)]
    assert award(2031, family)[0] == pytest.approx([0, 0, expected], abs=0.01)


def test_fostering_pay_alone_has_no_minimum_for_own_child():
    # Regs 17(3)(a) and 16(3)(a)(i) waive the minimum for 15 x 38 x £6.61.
    carer = adult(0, ONLY_FOSTERING, {"self_employment_income": 1000})
    family = [carer, three(2026, FOSTERED), three(2026)]
    assert award(2026, family)[0] == pytest.approx([0, 0, 3767.70], abs=0.01)


@pytest.mark.parametrize(
    "year,age,born,expected",
    [
        (2023, 3, 20200115, 3351.60),
        (2026, 3, 20230115, 3767.70),
        (2026, 2, 20240115, 10146.00),
        (2026, 1, 20250615, 13725.60),
        (2031, 1, 20300615, 15564.35),
    ],
)
@pytest.mark.parametrize("leave", [False, True])
def test_own_child_with_exempt_partner_or_new_foster_carer(
    year, age, born, expected, leave
):
    # Reg 15(4) allows an exempt partner beside a worker. Reg 17(3)(b)
    # allows a new trader even without profit. Neither needs a leave waiver.
    own = {"age": age, "date_of_birth": born, "is_child_parental_leave_is_for": leave}
    children = [three(year, FOSTERED), own]
    absence = ON_LEAVE if leave else {}
    families = []
    for exception, answer in itertools.product(
        [UNABLE, {"receives_carers_allowance": True}], [False, True, None]
    ):
        partner = adult(0, exception)
        if answer is not None:
            partner["foster_parent_work_agreed_for_free_hours"] = answer
        families.append([adult(0, ONLY_FOSTERING, absence), partner, *children])
    amounts = [expected] * len(families)
    after_targeted = expected - 15 * 38 * 8.90 if age == 2 else expected
    for profit in (0, -1000, 1):
        trader = adult(
            0,
            ONLY_FOSTERING,
            absence,
            {
                "self_employment_income": max(profit, 0),
                "trading_loss": max(-profit, 0),
                "tax_free_childcare_self_employment_start_up_period": True,
            },
        )
        families.extend([[trader, *children], [trader, trader, *children]])
        # A trading profit triggers the second carer's UC minimum
        # income floor here, taking earnings above the £15,400 targeted
        # limit unless they also qualify for the separate UC start-up.
        amounts.extend([after_targeted, expected if profit > 0 else after_targeted])
        if age == 2:
            uc_trader = {**trader, "uc_is_in_startup_period": True}
            families.append([uc_trader, uc_trader, *children])
            amounts.append(after_targeted)

    for family_members, result, top_up in zip(
        families, award(year, *families), amounts
    ):
        assert result[-2:] == pytest.approx([0, top_up], abs=0.01), family_members


def test_partner_job_ended_before_declaration_for_june_baby():
    child = {"age": 1, "date_of_birth": 20300615, **FOSTERED}
    carer = adult(30000, FOSTER_PARENT)
    ended = adult(30000, {"foster_parent_work_agreed_for_free_hours": False})
    omitted = adult(30000)
    results = award(2031, [carer, ended, child], [carer, omitted, child])
    assert [row[-1] for row in results] == pytest.approx([0, 15564.35], abs=0.01)


def test_exempt_carer_can_count_fostering_beside_exempt_former_worker():
    # Both adults can use the exception, but one must qualify as a worker.
    # The ordinary calculation counted the partner's former employment.
    allowance = {"receives_carers_allowance": True}
    carer = adult(0, ONLY_FOSTERING, allowance, {"self_employment_income": 1000})
    ended = {"foster_parent_work_agreed_for_free_hours": False}
    children = [three(2026, FOSTERED), three(2026)]
    results = award(
        2026,
        [carer, adult(30000, allowance, ended), *children],
        [carer, adult(30000, ended), *children],
    )
    assert [row[-1] for row in results] == pytest.approx([3767.70, 0], abs=0.01)


@pytest.mark.parametrize("year,own", [(2022, 0), (2023, 3351.60), (2026, 3767.70)])
def test_placement_without_care_plan_agreement(year, own):
    # 15 x 38 x £5.88 in 2023 or £6.61 in 2026, from the April 2023 term.
    placed = three(year, {"is_looked_after_by_local_authority": True})
    child = three(year)
    results = award(
        year,
        [adult(0, FOSTER_PARENT), placed, child],
        [adult(1000, FOSTER_PARENT), placed, child],
        [adult(0, FOSTER_PARENT), child],
        [adult(0), placed, child],
    )
    for row in results[:2]:
        assert row == pytest.approx([0, 0, own], abs=0.01)
    assert results[2:] == [[0, 0], [0, 0, 0]]


@pytest.mark.parametrize("profit", [0, 0.01, 1000, 25000])
def test_only_reported_outside_work_counts_for_placed_child(profit):
    children = [three(2026, FOSTERED), three(2026)]
    carer = adult(0, FOSTER_PARENT, {"self_employment_income": profit})
    omitted, declined = award(
        2026, [carer, *children], [{**carer, ANSWER: False}, *children]
    )
    assert omitted == pytest.approx([0, 3767.70 if profit else 0, 3767.70], abs=0.01)
    assert declined == pytest.approx([0, 0, 3767.70], abs=0.01)


def test_nil_profit_waives_only_the_carers_minimum():
    carer = adult(0, FOSTER_PARENT, {ANSWER: False})
    children = [three(2026, FOSTERED), three(2026)]
    # Partner needs £12.71 x 16 x 52. Both adults keep the £100,000 ceiling.
    minimum = 10_574.72
    for pay in (0, minimum - 0.01, minimum, minimum + 0.01):
        result = award(2026, [carer, adult(pay), *children])[0]
        own = 3767.70 if pay >= minimum else 0
        assert result == pytest.approx([0, 0, 0, own], abs=0.01)
    for income in (99_999.99, 100_000, 100_000.01):
        limit = {"adjusted_net_income": income}
        results = award(
            2026,
            [{**carer, **limit}, adult(30000), *children],
            [carer, adult(30000, limit), *children],
        )
        for row in results:
            own = 3767.70 if income <= 100_000 else 0
            assert row == pytest.approx([0, 0, 0, own], abs=0.01)
