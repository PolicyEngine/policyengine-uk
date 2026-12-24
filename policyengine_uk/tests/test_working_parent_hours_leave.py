"""Working parent hours on leave and in a self-employed start-up period.

From December 2022: SI 2022/1134 reg 16(3) waives the minimum income of a
parent on parental or sick leave, or paid for it, and reg 17(3)(b) that of a
self-employed person in a start-up period. SI 2016/1257 regs 8 and 7 did the
same from September 2017. The £100,000 limit applies to both.
"""

import itertools

import pytest

from policyengine_uk import Simulation

HOURS = "extended_childcare_entitlement"
NEITHER = {}
LEAVE = dict(tax_free_childcare_qualifying_temporary_absence=True)
START_UP = dict(tax_free_childcare_self_employment_start_up_period=True)


import numpy as np


def simulate(year, families, variables, reform=None):
    """One simulation of many households: each is (region, benefit units), and
    a benefit unit is a list of people's inputs. Returns each variable's
    values, and (household, benefit unit, person) for each person."""
    people, benunits, households, index = {}, {}, {}, []
    for h, (region, units) in enumerate(families):
        members = []
        for b, unit in enumerate(units):
            names = [f"p{h}_{b}_{i}" for i in range(len(unit))]
            for i, (name, inputs) in enumerate(zip(names, unit)):
                people[name] = {k: {year: v} for k, v in inputs.items()}
                index.append((h, b, i))
            benunits[f"b{h}_{b}"] = {"members": names}
            members += names
        households[f"h{h}"] = {"members": members, "region": {year: region}}
    situation = {"people": people, "benunits": benunits, "households": households}
    sim = Simulation(situation=situation, reform=reform)
    return {v: np.asarray(sim.calculate(v, year)) for v in variables}, index


NATIONS = ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND")


def adult(pay=0, **inputs):
    return dict(
        age=35,
        employment_income=pay,
        is_parent=True,
        is_claimant_or_partner=True,
        **inputs,
    )


def child(year):
    """Turned 3 in January, so has the universal hours all year."""
    return dict(
        age=3, date_of_birth=(year - 3) * 10_000 + 115, is_claimant_or_partner=False
    )


def test_a_parent_on_maternity_leave_keeps_the_hours():
    """2026-27, one parent earning £30,000 and the other on leave without pay.
    The 3-year-old's 15 hours above the universal ones are £6.61 x 38 x 15 =
    £3,767.70. The model used to give none."""
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[adult(30_000), adult(**LEAVE), child(2026)]]),
            ("LONDON", [[adult(30_000), adult(), child(2026)]]),
        ],
        [HOURS],
    )
    assert result[HOURS] == pytest.approx([3_767.70, 0], abs=0.01)


def test_a_new_business_needs_no_minimum_income():
    """A lone parent with £2,000 of profit, in a start-up period and not."""
    trader = adult(self_employment_income=2_000)
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[dict(trader, **START_UP), child(2026)]]),
            ("LONDON", [[trader, child(2026)]]),
        ],
        [HOURS],
    )
    assert result[HOURS] == pytest.approx([3_767.70, 0], abs=0.01)


def test_a_new_business_can_make_a_loss():
    """No profit yet, or a loss of £1,000: still a self-employed person."""
    result, _ = simulate(
        2026,
        [
            (
                "LONDON",
                [[adult(self_employment_income=x, **START_UP), child(2026)]],
            )
            for x in (0, -1_000)
        ],
        [HOURS],
    )
    assert result[HOURS] == pytest.approx([3_767.70] * 2, abs=0.01)


BABY = dict(age=0, date_of_birth=20251015, is_claimant_or_partner=False)
PER_CHILD = "extended_childcare_entitlement_per_child"


def test_the_leave_does_not_count_for_the_new_baby():
    """Nine months old on 15 July 2026, a baby would have two terms at £12.04:
    £12.04 x 38 x 30 x 2 / 3 = £9,150.40. The mother on leave for it has only
    the leave to rely on, so the 3-year-old alone gets hours. If she earns
    £30,000 as well, or the leave is for sickness, both do."""
    earner, mother = adult(30_000), adult(**LEAVE)
    sick = dict(BABY, is_child_parental_leave_is_for=False)
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[earner, mother, child(2026), BABY]]),
            ("LONDON", [[earner, adult(30_000, **LEAVE), child(2026), BABY]]),
        ],
        [PER_CHILD],
    )
    both = [0, 0, 3_767.70, 9_150.40]
    assert result[PER_CHILD] == pytest.approx([0, 0, 3_767.70, 0] + both, abs=0.01)
    result, _ = simulate(
        2026, [("LONDON", [[earner, mother, child(2026), sick]])], [PER_CHILD]
    )
    assert result[PER_CHILD] == pytest.approx(both, abs=0.01)


def test_other_routes_beside_a_new_baby():
    """Carer's leave is not for the baby, so both children keep their hours. A
    parent with limited capability for work needs a working partner, so a lone
    one on leave for the baby gets hours for the older child only."""
    carer = adult(tax_free_childcare_on_carers_leave=True)
    unable = adult(uc_limited_capability_for_WRA=True, **LEAVE)
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[adult(30_000), carer, child(2026), BABY]]),
            ("LONDON", [[adult(30_000), unable, child(2026), BABY]]),
            ("LONDON", [[carer, unable, child(2026), BABY]]),
            ("LONDON", [[unable, child(2026), BABY]]),
        ],
        [PER_CHILD],
    )
    both = [0, 0, 3_767.70, 9_150.40]
    assert result[PER_CHILD] == pytest.approx(
        both + both + both + [0, 3_767.70, 0], abs=0.01
    )


def test_an_older_adopted_child_can_be_the_one():
    """With only that child, the family gets no working parent hours."""
    adopted = dict(child(2026), is_child_parental_leave_is_for=True)
    result, _ = simulate(
        2026, [("LONDON", [[adult(30_000), adult(**LEAVE), adopted]])], [HOURS]
    )
    assert result[HOURS].tolist() == [0]


@pytest.mark.parametrize("year, counts", [(2023, False), (2024, True)])
def test_carers_leave_counts_from_april_2024(year, counts):
    """SI 2022/1134 reg 16(4), for a lone parent too."""
    carer = adult(tax_free_childcare_on_carers_leave=True)
    result, _ = simulate(year, [("LONDON", [[carer, child(year)]])], [HOURS])
    assert (result[HOURS][0] > 0) == counts


def test_the_income_limit_still_applies():
    """Exactly £100,000 is allowed, and a pound more is not."""
    result, _ = simulate(
        2026,
        [
            (
                "LONDON",
                [[adult(30_000), adult(property_income=x, **LEAVE), child(2026)]],
            )
            for x in (100_000, 100_001)
        ],
        [HOURS],
    )
    assert result[HOURS] == pytest.approx([3_767.70, 0], abs=0.01)


def test_a_parent_on_leave_counts_for_a_partner_who_is_a_carer():
    """Regs 14(3) and 15(4): the partner of a parent on leave can qualify
    through limited capability for work."""
    unable = adult(uc_limited_capability_for_WRA=True)
    result, _ = simulate(
        2026,
        [
            ("LONDON", [[adult(**LEAVE), unable, child(2026)]]),
            ("LONDON", [[adult(), unable, child(2026)]]),
        ],
        [HOURS],
    )
    assert result[HOURS] == pytest.approx([3_767.70, 0], abs=0.01)


@pytest.mark.parametrize("year", range(2017, 2027))
def test_every_couple_and_nation_since_the_scheme_began(year):
    """Each parent earns enough, too little, a loss or nothing, and is on
    leave, in a start-up period or neither. A second family in the home changes
    nothing, and other nations have no such hours."""

    def states():
        for pay, waiver in itertools.product(
            (30_000, 1_000, -1_000, 0), (NEITHER, LEAVE, START_UP)
        ):
            earns = pay == 30_000
            meets = earns or waiver is not NEITHER
            source = "employment_income" if pay >= 0 else "self_employment_income"
            yield dict(adult(), **{source: pay}, **waiver), meets

    second = [adult(30_000), child(year)]
    families, expected = [], []
    for n, ((a, a_meets), (b, b_meets)) in enumerate(
        itertools.product(states(), repeat=2)
    ):
        region = NATIONS[n // 6 % 4] if n % 6 == 0 else "LONDON"
        families.append((region, [[a, b, child(year)], second]))
        expected += [
            region == "LONDON" and a_meets and b_meets,
            region == "LONDON",
        ]
    result, _ = simulate(year, families, [HOURS])
    assert ((result[HOURS] > 0) == np.array(expected)).all()


def test_a_reform_to_the_minimum_hours_leaves_the_waiver():
    result, _ = simulate(
        2026,
        [("LONDON", [[adult(60_000), adult(**LEAVE), child(2026)]])],
        [HOURS],
        reform={
            "gov.dfe.extended_childcare_entitlement.minimum_weekly_hours": {"2026": 30}
        },
    )
    assert result[HOURS] == pytest.approx([3_767.70], abs=0.01)
