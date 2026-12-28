"""A rental loss comes off rent from a lodger above the limit (#3588).

ITTOIA 2005 s. 797 brings rent-a-room receipts above the limit into the profits
of the person's UK property business, with the limit (£7,500 from 2016-17,
£4,250 before) as a deduction. Expenses of other lettings come off the same
profits, so a loss on them does too. Profits below nil are nil.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

LODGER, RENTAL = "sublet_income", "property_income"
WAGES, INTEREST = "employment_income", "property_finance_costs"


def simulate(year, households, region="LONDON", reform=None):
    """Each household is a list of people; a couple shares a benefit unit."""
    people, benunits, homes = {}, {}, {}
    for h, members in enumerate(households):
        names = [f"p{h}_{i}" for i in range(len(members))]
        for name, facts in zip(names, members):
            people[name] = {
                "age": {year: 45},
                **{fact: {year: value} for fact, value in facts.items()},
            }
        benunits[f"b{h}"] = {"members": names}
        homes[f"h{h}"] = {"members": names, "region": {year: region}}
    return Simulation(
        situation=dict(people=people, benunits=benunits, households=homes),
        reform=reform,
    )


def values(sim, variable, year):
    return np.asarray(sim.calculate(variable, year), dtype=float)


def test_a_rental_loss_comes_off_the_lodgers_rent():
    """£10,500 less £7,500 is £3,000. A £3,000 loss takes it to nil, £1,000 to
    £2,000 and £5,000 no lower than nil. Tax on wages of £30,000 is £17,430 at
    20%, £3,486, and each £1,000 of profit adds £200."""
    losses = [0, 1_000, 3_000, 5_000]
    sim = simulate(
        2026,
        [[{WAGES: 30_000, LODGER: 10_500, RENTAL: -loss}] for loss in losses],
    )
    assert values(sim, "taxable_property_income", 2026) == pytest.approx(
        [3_000, 2_000, 0, 0]
    )
    assert values(sim, "income_tax", 2026) == pytest.approx(
        [4_086, 3_886, 3_486, 3_486], abs=0.01
    )
    # The tax on the lodger's rent is never more than all the property tax.
    assert values(sim, "rent_a_room_income_tax", 2026) == pytest.approx(
        [600, 400, 0, 0], abs=0.01
    )


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
@pytest.mark.parametrize(
    "year, limit", [(2015, 4_250), (2017, 7_500), (2021, 7_500), (2027, 7_500)]
)
def test_every_nation_and_year_nets_the_loss(year, limit, region):
    sim = simulate(
        year, [[{WAGES: 20_000, LODGER: limit + 2_500, RENTAL: -1_500}]], region
    )
    assert values(sim, "taxable_property_income", year) == pytest.approx([1_000])


def test_mortgage_interest_above_the_rent_nets_before_2020():
    """2018-19: half of £8,000 interest is deductible. Rent of £3,000 less
    £4,000 is a £1,000 loss, so £2,500 of the lodger's rent leaves £1,500."""
    person = {WAGES: 30_000, LODGER: 10_000, RENTAL: 3_000, INTEREST: 8_000}
    sim = simulate(2018, [[person]])
    assert values(sim, "taxable_property_income", 2018) == pytest.approx([1_500])


def test_one_partners_loss_stays_theirs():
    """The loss belongs to the person who lets the flat, and to no other
    household."""
    lodger = {WAGES: 30_000, LODGER: 10_500}
    loss = {WAGES: 30_000, RENTAL: -3_000}
    sim = simulate(2026, [[lodger, loss], [lodger], [loss]])
    assert values(sim, "taxable_property_income", 2026) == pytest.approx(
        [3_000, 0, 3_000, 0]
    )


def test_drawn_landlords_follow_the_law():
    """300 people: with no loss nothing moves, and receipts within the limit
    leave the loss with nothing to come off."""
    rng = np.random.default_rng(3588)
    rent = np.round(rng.uniform(0, 15_000, 300), 2)
    other = np.round(rng.uniform(-6_000, 6_000, 300), 2)
    rent[:20], other[20:40] = 0, 0
    sim = simulate(
        2026, [[{LODGER: float(r), RENTAL: float(o)}] for r, o in zip(rent, other)]
    )
    excess = np.maximum(0, rent - 7_500)
    # Rental profit within the £1,000 property allowance is relieved in full.
    counted = np.where((other > 0) & (other <= 1_000), 0, other)
    assert values(sim, "taxable_property_income", 2026) == pytest.approx(
        np.maximum(0, excess + counted), abs=0.01
    )


def test_a_reform_of_the_limit_moves_the_profit():
    """A £2,000 limit leaves £8,500 of £10,500, less the £3,000 loss."""
    reform = {
        "gov.hmrc.income_tax.rent_a_room.basic_amount": {"2026-01-01.2027-12-31": 2_000}
    }
    sim = simulate(2026, [[{LODGER: 10_500, RENTAL: -3_000}]], reform=reform)
    assert values(sim, "taxable_property_income", 2026) == pytest.approx([5_500])
