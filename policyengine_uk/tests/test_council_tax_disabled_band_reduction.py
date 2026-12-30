"""The council tax disabled band reduction (issue #3289).

SI 1992/554 regulation 4 (England and Wales) and SI 1992/1335 regulation 4 as
amended by SI 1999/756 (Scotland): a qualifying home is charged as if it were
one band lower, and a band A home is charged five ninths of band D.
"""

import random

import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset

REDUCED = "has_council_tax_disabled_band_reduction"
TAX = "simulated_council_tax"
BANDS = "ABCDEFGHI"
# Ninths of band D, LGFA 1992 s.5(1) and (1A).
NINTHS = dict(zip(BANDS, [6, 7, 8, 9, 11, 13, 15, 18, 21]))
# Three-hundred-and-sixtieths of band D, s.74(1) from April 2017.
SCOTLAND_2017 = dict(zip(BANDS, [240, 280, 320, 360, 473, 585, 705, 882]))
REGIONS = ["SOUTH_EAST", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def simulate(homes, year, reform=None):
    """Homes as (region, band, band D amount, reduction or None, ages)."""
    people, benunits, households = {}, {}, {}
    for h, (region, band, band_d, reduced, ages) in enumerate(homes):
        members = [f"p{h}_{m}" for m in range(len(ages))]
        for m, (name, age) in enumerate(zip(members, ages)):
            people[name] = {"age": {year: age}}
            benunits[f"b{h}_{m}"] = {"members": [name]}
        households[f"h{h}"] = {
            "members": members,
            "region": {year: region},
            "council_tax_band": {year: band},
            "council_tax_band_d_amount": {year: band_d},
        }
        if reduced is not None:
            households[f"h{h}"][REDUCED] = {year: reduced}
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


def ratio(region, band, year):
    if region == "SCOTLAND" and year >= 2017:
        return SCOTLAND_2017[band] / 360
    return NINTHS[band] / 9


def expected(region, band, band_d, reduced, year):
    if region == "NORTHERN_IRELAND":
        return 0
    if not reduced:
        return band_d * ratio(region, band, year)
    if band == "A":
        return band_d * 5 / 9
    return band_d * ratio(region, BANDS[BANDS.index(band) - 1], year)


@pytest.mark.parametrize("year", [2015, 2016, 2017, 2022, 2025, 2026, 2030])
def test_every_band_in_every_nation(year):
    homes = [
        (region, band, 1_800, reduced, [40])
        for region in REGIONS
        for band in (BANDS if region == "WALES" else BANDS[:-1])
        for reduced in (True, False, None)
    ]
    taxes = simulate(homes, year).calculate(TAX, year)
    for home, tax in zip(homes, taxes):
        assert tax == pytest.approx(expected(*home[:4], year), abs=0.01), home


@pytest.mark.parametrize("year", [2016, 2026])
def test_drawn_homes_pay_less_and_neighbours_do_not_matter(year):
    draw = random.Random(year)
    homes = []
    for _ in range(300):
        region = draw.choice(REGIONS)
        homes.append(
            (
                region,
                draw.choice(BANDS if region == "WALES" else BANDS[:-1]),
                draw.choice([0, draw.uniform(500, 3_000)]),
                draw.random() < 0.5,
                draw.choices([17, 18, 40, 80], k=draw.randint(1, 4)),
            )
        )
    simulation = simulate(homes, year)
    taxes = simulation.calculate(TAX, year)
    for home, tax in zip(homes, taxes):
        assert tax == pytest.approx(expected(*home[:4], year), abs=0.01), home
        region, band, band_d, reduced, _ = home
        if reduced and band_d and region != "NORTHERN_IRELAND":
            assert tax < expected(region, band, band_d, False, year)
    # The discount is taken from the reduced amount (regulation 4(4) and (5)).
    rates = simulation.calculate("council_tax_discount_rate", year)
    net = simulation.calculate("simulated_council_tax_less_discounts", year)
    # A home where everyone is under 18 is exempt, so nothing is due.
    adults_live_there = [max(home[4]) >= 18 for home in homes]
    due = taxes * (1 - rates) * adults_live_there
    assert list(net) == pytest.approx(list(due), abs=0.01)


def test_band_i_outside_wales_is_left_alone():
    homes = [
        (region, "I", 1_800, reduced, [40])
        for region in ("SOUTH_EAST", "SCOTLAND")
        for reduced in (True, False)
    ]
    taxes = simulate(homes, 2026).calculate(TAX, 2026)
    assert taxes[0] == taxes[1]
    assert taxes[2] == taxes[3]


def test_payments_count_the_disabled_band_reduction():
    """All read the charged band, but Wales in 2026 pays every reduced home."""
    homes = [
        (region, band, 1_800, reduced, [40])
        for region in REGIONS
        for band in BANDS
        if (region, band) != ("SCOTLAND", "I")
        for reduced in (True, False)
    ]
    for variable, year, amount in [
        ("ebr_council_tax_rebate", 2022, 150),
        ("household_energy_payment", 2026, 100),
    ]:
        paid = simulate(homes, year).calculate(variable, year)
        for (region, band, _, reduced, _), payment in zip(homes, paid):
            due = region != "NORTHERN_IRELAND" and (
                band in "ABCD"
                or (reduced and (band == "E" or (region == "WALES" and year == 2026)))
            )
            assert payment == due * amount, (variable, region, band, reduced)


def test_reforms_move_the_reduced_charge():
    root = "gov.local_authorities.council_tax."
    homes = [
        ("SOUTH_EAST", "A", 1_800, True, [40]),
        ("SOUTH_EAST", "E", 1_800, True, [40]),
        ("SCOTLAND", "F", 1_800, True, [40]),
    ]
    for reform, taxes in [
        ({root + "disabled_band_reduction.band_a_ratio": {"2026": 0.5}}, [900, 1_800]),
        ({root + "band_ratios.england.D": {"2026": 0.9}}, [900, 1_620]),
        ({root + "band_ratios.scotland.E": {"2026": 1.5}}, [1_000, 1_800, 2_700]),
    ]:
        result = simulate(homes, 2026, reform).calculate(TAX, 2026)
        assert list(result)[: len(taxes)] == pytest.approx(taxes, abs=0.01)


def test_scottish_high_value_bands_also_drop_one_band():
    """Bands I and J of the proposed table: J pays I, and I pays H."""
    reform = {"gov.contrib.scotland.high_value_council_tax.in_effect": {"2028": True}}
    values = [1_500_000, 3_000_000]
    additions = {}
    for reduced in (False, True):
        homes = [("SCOTLAND", "H", 1_800, reduced, [40])] * 2
        simulation = simulate(homes, 2028, reform)
        simulation.set_input("tenure_type", 2028, ["OWNED_OUTRIGHT"] * 2)
        simulation.set_input("main_residence_value", 2028, values)
        scheme = simulation.tax_benefit_system.parameters(
            "2028-04-01"
        ).gov.contrib.scotland.high_value_council_tax
        additions[reduced] = simulation.calculate(
            "scottish_high_value_council_tax", 2028
        )
    h, g = 882 / 360, 705 / 360
    i, j = scheme.band_i_ratio, scheme.band_j_ratio
    assert list(additions[False]) == pytest.approx(
        [1_800 * (i - h), 1_800 * (j - h)], abs=0.02
    )
    assert list(additions[True]) == pytest.approx(
        [1_800 * (h - g), 1_800 * (i - g)], abs=0.02
    )


@pytest.mark.parametrize(
    "region, authority",
    [("SCOTLAND", "CITY_OF_EDINBURGH"), ("WALES", "CARDIFF")],
)
@pytest.mark.parametrize(
    "variable, year, amount",
    [("ebr_council_tax_rebate", 2022, 150), ("household_energy_payment", 2026, 100)],
)
def test_a_neighbours_charged_band_pays_no_band_e_home(
    region, authority, variable, year, amount
):
    """Only the first home enters the band it is charged."""
    home = {
        "region": {year: region},
        "local_authority": {year: authority},
        "council_tax_reduction": {year: 0},
    }
    simulation = Simulation(
        situation={
            "people": {name: {"age": {year: 40}} for name in "ab"},
            "households": {
                "first": {
                    **home,
                    "members": ["a"],
                    "council_tax_band": {year: "D"},
                    "council_tax_band_after_disabled_band_reduction": {year: "D"},
                },
                "second": {
                    **home,
                    "members": ["b"],
                    "council_tax_band": {year: "E"},
                },
            },
        }
    )
    assert list(simulation.calculate(variable, year)) == [amount, 0]


@pytest.mark.parametrize("region", ["SCOTLAND", "WALES"])
@pytest.mark.parametrize(
    "variable, year, amount",
    [("ebr_council_tax_rebate", 2022, 150), ("household_energy_payment", 2026, 100)],
)
def test_a_charged_band_alone_pays_no_band_e_home(region, variable, year, amount):
    """A copied dataset gives a home that enters no charged band the default, D."""
    ids = [1, 2, 3]
    dataset = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "person_benunit_id": ids,
                "person_household_id": ids,
                "age": [40] * 3,
            }
        ),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": [1.0] * 3,
                "region": [region] * 3,
                "council_tax": [1_500.0] * 3,
                "rent": [0.0] * 3,
                "tenure_type": ["OWNED_OUTRIGHT"] * 3,
                "council_tax_reduction": [0.0] * 3,
                "council_tax_band": ["D", "E", "E"],
                "council_tax_band_after_disabled_band_reduction": ["D"] * 3,
                REDUCED: [False, False, True],
            }
        ),
        fiscal_year=year,
    )
    payments = Simulation(dataset=dataset).calculate(variable, year)
    assert list(payments) == [amount, 0, amount]


@pytest.mark.parametrize("region", ["SCOTLAND", "WALES"])
@pytest.mark.parametrize(
    "variable, year, amount",
    [("ebr_council_tax_rebate", 2022, 150), ("household_energy_payment", 2026, 100)],
)
def test_a_copied_dataset_pays_the_same(region, variable, year, amount):
    """The first home's charged band gives the others band D in the copy."""
    home = {
        "region": region,
        "council_tax": 1_500,
        "council_tax_reduction": 0,
        "rent": 0,
        "tenure_type": "OWNED_OUTRIGHT",
    }
    homes = {
        "a": {
            "council_tax_band": "D",
            "council_tax_band_after_disabled_band_reduction": "D",
        },
        "b": {"council_tax_band": "E"},
        "c": {"council_tax_band": "E", REDUCED: True},
        "d": {"council_tax_band": "F", REDUCED: True},
    }
    situation = {
        "people": {name: {"age": {year: 40}} for name in homes},
        "households": {
            f"home {name}": {
                "members": [name],
                **{k: {year: v} for k, v in {**home, **entries}.items()},
            }
            for name, entries in homes.items()
        },
    }
    simulation = Simulation(situation=situation)
    simulation.default_input_period = year
    copy = Simulation(dataset=simulation.dataset.copy())
    # Wales paid any band with the reduction in 2026-27.
    band_e_charged = amount if (region, year) == ("WALES", 2026) else 0
    for sim in (simulation, copy):
        assert list(sim.calculate(variable, year)) == [
            amount,
            0,
            amount,
            band_e_charged,
        ]
