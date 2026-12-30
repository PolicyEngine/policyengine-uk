"""A home keeps its own entered value beside a household that enters another
year's value.

The high value charges compare a home with limits in the prices of the year
its value was entered for. Each household's own latest entry decides that year.
"""

import itertools

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

ENGLAND = "high_value_council_tax_surcharge_liability"
SCOTLAND = "scottish_high_value_council_tax"
BAND_D = 2_502.59
SCOTTISH_BANDS = {
    "gov.contrib.scotland.high_value_council_tax.in_effect": {
        "2028-01-01.2100-12-31": True
    }
}
# What each home of the English tests owes from 2030, in the charges of 2028.
ENGLISH_HOMES = {
    # £3 million in 2026 is in the band from £2.5 to £3.5 million.
    "entered for 2026": ({2026: 3_000_000}, 3_500),
    # Entered again as nothing: an entry, not an omission.
    "sold by 2030": ({2026: 3_000_000, 2030: 0}, 0),
    # £9 million is above £5 million in any of these years' prices.
    "entered again for 2030": ({2026: 3_000_000, 2030: 9_000_000}, 7_500),
}


def simulation_of(homes, region, value, reform=None):
    people, households = {}, {}
    for number, entries in enumerate(homes):
        people[f"p{number}"] = {"age": {2026: 40}}
        households[f"h{number}"] = {
            "members": [f"p{number}"],
            "region": {2026: region},
            "tenure_type": {2026: "OWNED_OUTRIGHT"},
            "council_tax_band": {2026: "D"},
            value: entries,
        }
        if value == "additional_home_value":
            households[f"h{number}"]["additional_home_country"] = {2026: "ENGLAND"}
    return Simulation(
        situation={"people": people, "households": households}, reform=reform
    )


@pytest.mark.parametrize("value", ["main_residence_value", "additional_home_value"])
@pytest.mark.parametrize("order", list(itertools.permutations(ENGLISH_HOMES)))
def test_each_english_home_owes_by_its_own_entry(value, order):
    homes = [ENGLISH_HOMES[name] for name in order]
    simulation = simulation_of([entries for entries, _ in homes], "LONDON", value)
    # The published charges grow with the model's lagged CPI from 2028.
    cpi = simulation.tax_benefit_system.parameters.get_child(
        "gov.economic_assumptions.indices.obr.lagged_cpi"
    )
    for year in (2028, 2029, 2030, 2031, 2037):
        # Before 2030 all three have the entry for 2026.
        charges = [owed if year >= 2030 else 3_500 for _, owed in homes]
        np.testing.assert_allclose(
            simulation.calculate(ENGLAND, year),
            np.array(charges) * cpi(f"{year}-01-01") / cpi("2028-01-01"),
            rtol=0,
            atol=0.01,
            err_msg=str(year),
        )


@pytest.mark.parametrize("value", [1_500_000, 2_500_000])
@pytest.mark.parametrize("reduced", [False, True])
@pytest.mark.parametrize("first", [False, True])
def test_a_scottish_home_owes_what_it_owes_alone(value, reduced, first):
    """Band I costs 1,039 and band J 1,666 for each 360 of band D. With the
    disabled reduction a home is charged the band below: band C's 320 instead
    of band D's 360 now, and band H's 882 or band I's with the change."""
    own, other = {2026: value}, {2026: 300_000, 2030: 300_000}
    homes = [own, other] if first else [other, own]
    simulation = simulation_of(
        homes, "SCOTLAND", "main_residence_value", SCOTTISH_BANDS
    )
    new = 1_039 if value < 2_000_000 else 1_666
    now = 360
    if reduced:
        new, now = (882 if value < 2_000_000 else 1_039), 320
    row = 0 if first else 1
    for year in (2029, 2030, 2031, 2037, 2045):
        simulation.set_input("council_tax_band_d_amount", year, np.full(2, BAND_D))
        simulation.set_input(
            "simulated_council_tax", year, np.full(2, BAND_D * now / 360)
        )
        simulation.set_input(
            "has_council_tax_disabled_band_reduction", year, np.full(2, reduced)
        )
        owed = simulation.calculate(SCOTLAND, year)
        assert owed[row] == pytest.approx(BAND_D * (new - now) / 360, abs=0.01), year
        assert owed[1 - row] == 0, year
