"""Three firm charges supplied as amounts: the close-out of f54, f57 and f58.

- ``firm_building_safety_levy_paid`` is a variable row of the fee table, in
  ``firm_statutory_levies`` only, like ``firm_cil_paid``.
- ``firm_hgv_vehicle_excise_duty`` is the supplied
  ``firm_hgv_vehicle_excise_duty_paid`` floored at 0, in ``firm_tax`` and
  ``firm_only_tax``.
- ``firm_car_vehicle_excise_duty`` is the supplied
  ``firm_car_vehicle_excise_duty_paid`` floored at 0, in ``firm_tax`` only.

With the three inputs at their default of 0, a firm with every input of the
small levies gate (and £1,000 of CIL) has the totals pinned at 2eaca28fb, the
base of this change, from 2016 to 2028. Each supplied amount adds exactly
itself to its own totals and to no other.
"""

from pathlib import Path

import numpy as np
import pytest
import yaml

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.fee_table import read_table
from policyengine_uk.tests.test_firm_small_levies_totals import (
    NEW_INPUTS,
    OLD_INPUTS,
)
from policyengine_uk.variables.gov.fees.fee_table import TABLE_DIR

YEARS = tuple(range(2016, 2029))
LEVY = "firm_building_safety_levy_paid"
HGV_INPUT = "firm_hgv_vehicle_excise_duty_paid"
CAR_INPUT = "firm_car_vehicle_excise_duty_paid"
HGV = "firm_hgv_vehicle_excise_duty"
CAR = "firm_car_vehicle_excise_duty"
INPUTS = (LEVY, HGV_INPUT, CAR_INPUT)
TOTALS = ("firm_tax", "firm_only_tax", "firm_statutory_levies")
# The totals each supplied amount belongs in.
MEMBERSHIP = {
    LEVY: {"firm_statutory_levies"},
    HGV: {"firm_tax", "firm_only_tax"},
    CAR: {"firm_tax"},
}
CIL = 1_000.0

# firm_tax and firm_only_tax of the GATE firm, computed at 2eaca28fb before
# the three inputs existed. firm_statutory_levies was the £1,000 of CIL in
# every year.
PINNED = {
    "firm_tax": {
        2016: 18_675_136,
        2017: 19_020_556,
        2018: 20_515_452,
        2019: 21_805_276,
        2020: 22_254_290,
        2021: 22_706_924,
        2022: 25_929_000,
        2023: 30_341_534,
        2024: 46_954_368,
        2025: 50_722_512,
        2026: 64_252_716,
        2027: 67_376_016,
        2028: 69_491_120,
    },
    "firm_only_tax": {
        2016: 18_214_590,
        2017: 18_559_354,
        2018: 20_056_380,
        2019: 21_347_634,
        2020: 21_796_998,
        2021: 22_211_872,
        2022: 25_390_440,
        2023: 29_844_438,
        2024: 30_351_714,
        2025: 32_797_892,
        2026: 44_425_540,
        2027: 46_301_284,
        2028: 48_415_000,
    },
    "firm_statutory_levies": {year: CIL for year in YEARS},
}

# A small company, so its totals are exact in single precision.
BASE = {
    "firm_legal_form": "COMPANY",
    "firm_taxable_trading_profit": 1_000_000.0,
    "firm_paybill": 400_000.0,
    "firm_employees": 10.0,
}
AMOUNTS = {LEVY: 2_500.0, HGV_INPUT: 5_000.0, CAR_INPUT: 3_000.0}
HGV_LEVY_COUNTS = {
    f"firm_hgv_levy_vehicles_{band}_{euro}": 2.0
    for band in ("band_a", "band_b", "band_c")
    for euro in ("euro_6", "not_euro_6")
}


def by_year(inputs: dict) -> dict:
    return {name: {year: value for year in YEARS} for name, value in inputs.items()}


def values(simulation, variable, year) -> np.ndarray:
    return np.asarray(simulation.calculate(variable, year), dtype=float)


@pytest.fixture(scope="module")
def variables():
    return CountryTaxBenefitSystem().variables


@pytest.fixture(scope="module")
def gate():
    return Simulation(
        situation={
            "firms": {
                "gate": by_year({**OLD_INPUTS, **NEW_INPUTS, "firm_cil_paid": CIL})
            }
        }
    )


@pytest.fixture(scope="module")
def supplied():
    firms = {
        "twin": by_year(BASE),
        **{name: by_year({**BASE, name: value}) for name, value in AMOUNTS.items()},
        "all_three": by_year({**BASE, **AMOUNTS}),
        "negative": by_year({**BASE, HGV_INPUT: -400.0, CAR_INPUT: -300.0}),
        "counts_only": by_year({**BASE, **HGV_LEVY_COUNTS}),
        "counts_and_duty": by_year(
            {**BASE, **HGV_LEVY_COUNTS, HGV_INPUT: AMOUNTS[HGV_INPUT]}
        ),
    }
    return Simulation(situation={"firms": firms}), list(firms)


def column(simulation_and_names, variable, year, name):
    simulation, names = simulation_and_names
    return values(simulation, variable, year)[names.index(name)]


# Structure


def test_inputs_are_hidden_firm_inputs_defaulting_to_0(variables):
    for name in INPUTS:
        variable = variables[name]
        assert variable.entity.key == "firm", name
        assert variable.definition_period == "year", name
        assert variable.hidden_input, name
        assert variable.default_value == 0, name
        assert variable.unit == "currency-GBP", name
        assert not (variable.formulas or variable.adds), name
        assert "amount supplied by the firm" in variable.documentation, name


def test_each_amount_is_a_term_of_its_totals_only(variables):
    totals = (*TOTALS, "firm_borne_tax", "firm_statutory_cost")
    for term, members in MEMBERSHIP.items():
        for total in totals:
            assert (term in variables[total].adds) == (total in members), (term, total)
    # The car duty is in firm_tax but not firm_only_tax.
    assert CAR in variables["firm_tax"].adds
    assert CAR not in variables["firm_only_tax"].adds


def test_the_levy_is_a_variable_row_beside_cil():
    rows = {
        row.variable: row
        for row in read_table(str(TABLE_DIR), "gov.fees")
        if row.shape == "variable"
    }
    levy, cil = rows[LEVY], rows["firm_cil_paid"]
    assert levy.body == cil.body == "charging_authorities"
    assert levy.total == cil.total == "firm_statutory_levies"
    assert levy.nations == cil.nations == ("ENGLAND",)


def test_the_levy_row_is_in_force_from_1_october_2026():
    row = yaml.safe_load((Path(TABLE_DIR) / "charging_authorities.yaml").read_text())
    values = row["building_safety_levy"]["in_force"]["values"]
    assert {str(date): value for date, value in values.items()} == {
        "2000-01-01": False,
        "2026-10-01": True,
    }
    # The model reads the switch once a year, so it is on from 2027-28. A
    # variable row is not switched by it: a 2026-27 amount still counts.
    in_force = CountryTaxBenefitSystem().parameters.gov.fees.charging_authorities
    in_force = in_force.building_safety_levy.in_force
    assert not in_force("2026-01-01")
    assert in_force("2027-01-01")


# A firm with every earlier input and none of the three


@pytest.mark.parametrize("year", YEARS)
def test_defaults_give_0(gate, year):
    for name in (*INPUTS, HGV, CAR):
        assert values(gate, name, year)[0] == 0, name


@pytest.mark.parametrize("total", TOTALS)
@pytest.mark.parametrize("year", YEARS)
def test_defaults_leave_the_totals_pinned_at_the_base(gate, total, year):
    assert gate.calculate(total, year)[0] == np.float32(PINNED[total][year])


# Supplied amounts


@pytest.mark.parametrize("year", YEARS)
@pytest.mark.parametrize("name", list(AMOUNTS))
def test_each_amount_adds_exactly_itself_to_its_own_totals(supplied, name, year):
    term = {LEVY: LEVY, HGV_INPUT: HGV, CAR_INPUT: CAR}[name]
    assert column(supplied, term, year, name) == AMOUNTS[name]
    for total in TOTALS:
        change = column(supplied, total, year, name) - column(
            supplied, total, year, "twin"
        )
        expected = AMOUNTS[name] if total in MEMBERSHIP[term] else 0
        assert change == pytest.approx(expected, abs=0.01), total


@pytest.mark.parametrize("year", YEARS)
def test_the_three_amounts_together_add_their_sum(supplied, year):
    expected = {
        "firm_tax": AMOUNTS[HGV_INPUT] + AMOUNTS[CAR_INPUT],
        "firm_only_tax": AMOUNTS[HGV_INPUT],
        "firm_statutory_levies": AMOUNTS[LEVY],
    }
    for total, amount in expected.items():
        change = column(supplied, total, year, "all_three") - column(
            supplied, total, year, "twin"
        )
        assert change == pytest.approx(amount, abs=0.01), total


@pytest.mark.parametrize("year", (2016, 2026))
def test_a_negative_amount_counts_as_0(supplied, year):
    assert column(supplied, HGV, year, "negative") == 0
    assert column(supplied, CAR, year, "negative") == 0
    for total in TOTALS:
        assert column(supplied, total, year, "negative") == column(
            supplied, total, year, "twin"
        ), total


@pytest.mark.parametrize("year", (2025, 2026, 2027))
def test_hgv_duty_and_the_road_user_levy_add_with_no_overlap(supplied, year):
    road_user_levy = column(supplied, "firm_hgv_road_user_levy", year, "counts_only")
    assert road_user_levy > 0
    assert (
        column(supplied, "firm_hgv_road_user_levy", year, "counts_and_duty")
        == road_user_levy
    )
    assert column(supplied, HGV, year, "counts_only") == 0
    for total in ("firm_tax", "firm_only_tax"):
        twin = column(supplied, total, year, "twin")
        assert column(supplied, total, year, "counts_only") - twin == pytest.approx(
            road_user_levy, abs=0.01
        )
        assert column(supplied, total, year, "counts_and_duty") - twin == (
            pytest.approx(road_user_levy + AMOUNTS[HGV_INPUT], abs=0.01)
        )


def test_a_levy_amount_supplied_before_1_october_2026_is_counted_like_cil():
    # A variable row is not switched by in_force: an amount supplied for a
    # year is counted in that year, as for CIL. The docs say to supply
    # nothing before 2026-27.
    simulation = Simulation(
        situation={
            "firms": {
                "levy": {LEVY: {2025: 2_500.0}},
                "cil": {"firm_cil_paid": {2025: 2_500.0}},
            }
        }
    )
    levies = values(simulation, "firm_statutory_levies", 2025)
    assert levies.tolist() == [2_500.0, 2_500.0]
