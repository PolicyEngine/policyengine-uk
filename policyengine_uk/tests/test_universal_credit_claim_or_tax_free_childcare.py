"""What a family gives up when it takes Tax-Free Childcare instead of claiming
Universal Credit.

An award brings other money with it: Scottish Child Payment, the means-tested
Cost of Living Payments of 2022-23 and 2023-24 (Social Security (Additional
Payments) Acts 2022 and 2023, s. 1) and Scotland's Winter Heating Payment (SSI
2023/16 regs 4 and 9). A declaration for Tax-Free Childcare takes away a
student's Childcare Grant (SI 2011/1986 reg. 45(3B)). The family takes the
top-up only if its household has more with it than with the claim.
"""

import itertools

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.household_subset import (
    TAKEN_FROM_WHOLE_POPULATION,
    WHOLE_POPULATION,
    WHOLE_POPULATION_VARIABLES,
)

CHOICE = "forgoes_universal_credit_for_tax_free_childcare"
NET = "household_net_income"
AWARD, TOP_UP = "universal_credit", "tax_free_childcare"


def parent(pay, age=39, **inputs):
    return dict(
        age=age,
        employment_income=pay,
        hours_worked=1_900,
        is_parent=True,
        is_claimant_or_partner=True,
        **inputs,
    )


def child(age, born, spending, **inputs):
    return dict(
        age=age,
        date_of_birth=born,
        childcare_expenses=spending,
        is_parent=False,
        is_claimant_or_partner=False,
        **inputs,
    )


def simulate(year, homes, variables, choice=None):
    """One simulation of many homes. Each is (region, families), and a family
    is (people, inputs of the benefit unit). ``choice`` enters whether every
    family forgoes the award. Returns each variable's total in each home."""
    people, benunits, households = {}, {}, {}
    for h, (region, families) in enumerate(homes):
        members = []
        for f, (family, inputs) in enumerate(families):
            names = [f"p{h}_{f}_{i}" for i in range(len(family))]
            for name, person in zip(names, family):
                people[name] = {k: {year: v} for k, v in person.items()}
            inputs = dict(inputs)
            if choice is not None:
                inputs[CHOICE] = choice
            benunits[f"b{h}_{f}"] = {
                "members": names,
                **{k: {year: v} for k, v in inputs.items()},
            }
            members += names
        households[f"h{h}"] = {"members": members, "region": {year: region}}
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    )
    return {
        name: np.asarray(simulation.calculate(name, year, map_to="household"))
        for name in variables
    }


def one(year, region, people, variables, **inputs):
    result = simulate(year, [(region, [(people, inputs)])], variables)
    return [float(result[name][0]) for name in variables]


SCOTLAND_2022 = [
    parent(60_000, childcare_grant_full_time_student=False),
    child(11, 20110505, 20_000, dla_sc_category="MIDDLE"),
    child(6, 20160901, 20_000),
]
SCOTLAND_2026 = [
    parent(47_050, childcare_grant_full_time_student=False),
    parent(14_000, age=37),
    child(6, 20200901, 12_000, dla_m_category="LOWER"),
]


def test_a_cost_of_living_payment_is_weighed_with_the_award():
    """Scotland, 2022-23. The claim brings 4,792.94 of Universal Credit, 1,000
    of Scottish Child Payment and 650 of Cost of Living Payment: 6,442.94,
    more than 6,000 of top-up."""
    award, top_up, scottish, living, net = one(
        2022,
        "SCOTLAND",
        SCOTLAND_2022,
        [
            AWARD,
            TOP_UP,
            "scottish_child_payment",
            "cost_of_living_means_tested_payment",
            NET,
        ],
    )
    assert [award, scottish, living] == pytest.approx([4_792.94, 1_000, 650], abs=0.01)
    assert top_up == 0
    assert net == pytest.approx(51_306.81, abs=0.01)


def test_the_winter_heating_payment_is_weighed_with_the_award():
    """Scotland, 2026-27. The claim brings 925.05 of Universal Credit, 1,466.40
    of Scottish Child Payment and 62 of Winter Heating Payment: 2,453.45, more
    than 2,400 of top-up."""
    award, top_up, scottish, heating, net = one(
        2026,
        "SCOTLAND",
        SCOTLAND_2026,
        [AWARD, TOP_UP, "scottish_child_payment", "winter_heating_payment", NET],
    )
    assert [award, scottish, heating] == pytest.approx([925.05, 1_466.40, 62], abs=0.01)
    assert top_up == 0
    assert net == pytest.approx(55_518.10, abs=0.01)


@pytest.mark.parametrize(
    "pay, takes_top_up, net", [(41_000, False, 38_412), (45_000, True, None)]
)
def test_either_side_of_the_limit_in_2022_23(pay, takes_top_up, net):
    """A lone parent in London with 10,000 of childcare for a child of 13 on
    middle rate care: a top-up of 2,000. On 41,000 of pay the award is 1,882
    and the Cost of Living Payment 650. On 45,000 there is no longer enough
    of an award."""
    people = [parent(pay), child(13, 20090505, 10_000, dla_sc_category="MIDDLE")]
    award, top_up, living, result = one(
        2022,
        "LONDON",
        people,
        [AWARD, TOP_UP, "cost_of_living_means_tested_payment", NET],
    )
    assert (top_up > 0) == takes_top_up
    assert (award > 0) != takes_top_up
    assert living == (0 if takes_top_up else 650)
    if net is not None:
        assert award == pytest.approx(1_882, abs=1)
        assert result == pytest.approx(net, abs=1)


def test_the_childcare_grant_is_weighed_with_the_top_up():
    """2023-24, a full-time student on 16,500 with 20,000 of childcare who
    claims Universal Credit without its childcare element. The grant is not
    refused for the award itself, so the claim keeps both."""
    student = parent(
        16_500,
        childcare_grant_full_time_student=True,
        childcare_grant_student_finance_eligible=True,
    )
    people = [student, child(13, 20100505, 20_000, dla_sc_category="MIDDLE")]
    award, top_up, grant, net = one(
        2023,
        "LONDON",
        people,
        [AWARD, TOP_UP, "childcare_grant", NET],
        would_claim_uc_childcare=False,
    )
    assert award > 0
    assert grant > 0
    assert top_up == 0
    assert net == pytest.approx(35_490, abs=1)


def test_a_family_that_does_not_claim_has_no_choice_to_make():
    for inputs, takes_top_up in (
        (dict(would_claim_uc=False), True),
        (dict(would_claim_tfc=False), False),
    ):
        award, top_up, forgoes = one(
            2022, "SCOTLAND", SCOTLAND_2022, [AWARD, TOP_UP, CHOICE], **inputs
        )
        assert (top_up > 0) == takes_top_up
        assert (award > 0) != takes_top_up
        assert forgoes == 0


def grid():
    """Lone parents, couples and two families in a home around the pay at
    which the choice turns, in the two nations where most hangs on it."""
    homes = []
    for region, pay, spending, disability in itertools.product(
        ("LONDON", "SCOTLAND"),
        (12_000, 36_000, 42_000, 48_000, 60_000),
        (5_000, 20_000),
        ({}, dict(dla_sc_category="MIDDLE")),
    ):
        lone = ([parent(pay), child(6, 0, spending, **disability)], {})
        couple = (
            [
                parent(pay * 0.7),
                parent(pay * 0.6, age=37),
                child(6, 0, spending, **disability),
                child(2, 0, spending),
            ],
            {},
        )
        homes += [(region, [lone]), (region, [couple]), (region, [lone, couple])]
    return homes


@pytest.mark.parametrize("year", [2022, 2023, 2026])
def test_no_choice_leaves_a_home_with_less_than_the_claim(year):
    """The choice gives each home at least what it has when all its families
    claim, and what the top-up brings where that is more. A lone family's
    choice is the better of the two wherever its top-up beats its award."""
    homes = [
        (
            region,
            [
                (
                    [
                        {
                            **person,
                            **(
                                {"date_of_birth": (year - person["age"]) * 10_000 + 201}
                                if "date_of_birth" in person
                                else {}
                            ),
                        }
                        for person in people
                    ],
                    inputs,
                )
                for people, inputs in families
            ],
        )
        for region, families in grid()
    ]
    chosen = simulate(year, homes, [NET, CHOICE])
    claims = simulate(year, homes, [NET], choice=False)[NET]
    forgoes = simulate(year, homes, [NET], choice=True)[NET]
    alone = np.array([len(families) == 1 for _, families in homes])
    assert (chosen[NET] >= claims - 0.02).all()
    takes_top_up = chosen[CHOICE] > 0
    assert 0 < takes_top_up.sum() < len(homes)
    assert (chosen[NET][takes_top_up] > claims[takes_top_up]).all()
    assert chosen[NET][alone & takes_top_up] == pytest.approx(
        forgoes[alone & takes_top_up], abs=0.02
    )


def test_two_families_in_a_home_choose_as_they_would_alone():
    """The choice of one does not carry over to the other, whichever comes
    first, or to another home in the same simulation."""
    claims = (SCOTLAND_2022, {})
    takes_top_up = (
        [parent(75_000, age=40), child(6, 20160901, 10_000), child(3, 20190501, 9_000)],
        {},
    )
    alone = simulate(
        2022,
        [("SCOTLAND", [claims]), ("SCOTLAND", [takes_top_up])],
        [AWARD, TOP_UP],
    )
    together = simulate(
        2022,
        [
            ("SCOTLAND", [claims, takes_top_up]),
            ("SCOTLAND", [takes_top_up, claims]),
        ],
        [AWARD, TOP_UP],
    )
    assert alone[AWARD][0] > 0 and alone[TOP_UP][0] == 0
    assert alone[TOP_UP][1] > 0
    for name in (AWARD, TOP_UP):
        assert together[name] == pytest.approx([alone[name].sum()] * 2, abs=0.01)


def test_only_homes_with_a_choice_are_compared(monkeypatch):
    """Each side of the comparison is worked out for the two homes whose
    top-up beats an award, not for the other two, and reads nothing beyond
    them: no weighted rank or total, which would come out different."""
    sides, worked_out = [], set()
    set_input, run_formula = Simulation.set_input, Simulation._run_formula

    def recording(simulation, name, period, value):
        if name == CHOICE:
            sides.append(len(value))
        return set_input(simulation, name, period, value)

    def watching(simulation, variable, population, period):
        if getattr(simulation, WHOLE_POPULATION, None) is not None:
            worked_out.add(variable.name)
        return run_formula(simulation, variable, population, period)

    monkeypatch.setattr(Simulation, "set_input", recording)
    monkeypatch.setattr(Simulation, "_run_formula", watching)
    no_top_up = [parent(30_000), child(6, 20160901, 0)]
    no_award = [parent(95_000), child(6, 20160901, 5_000)]
    homes = [no_top_up, SCOTLAND_2022, no_award, SCOTLAND_2022]
    result = simulate(2022, [("SCOTLAND", [(x, {})]) for x in homes], [CHOICE])
    assert result[CHOICE].tolist() == [0, 0, 0, 0]
    assert sides and set(sides) == {2}, sides
    assert "cost_of_living_support_payment" in worked_out
    assert not worked_out & (WHOLE_POPULATION_VARIABLES - TAKEN_FROM_WHOLE_POPULATION)


def test_a_debt_does_not_move_the_choice():
    """Deductions repay what the family owes whether or not it claims, so a
    deduction from the award doesn't turn it to the top-up."""
    result = simulate(
        2022,
        [
            ("SCOTLAND", [(SCOTLAND_2022, inputs)])
            for inputs in (
                {},
                dict(
                    uc_deduction_random_draw=0.0,
                    uc_latent_deduction_rate=0.15,
                    uc_deduction_combination="ADVANCE_ONLY",
                ),
            )
        ],
        [CHOICE, "uc_deductions", AWARD],
    )
    assert result[CHOICE].tolist() == [0, 0]
    assert result["uc_deductions"][0] == 0
    assert result["uc_deductions"][1] > 6_442.94 - 6_000
    assert result[AWARD].sum() == pytest.approx(
        2 * 4_792.94 - result["uc_deductions"][1], abs=0.02
    )
