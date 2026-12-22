"""Gate for air passenger duty, diverted profits tax and its successor, and
firm alcohol and tobacco duty.

Placement:

- ``air_passenger_duty``, ``diverted_profits_tax`` and
  ``unassessed_transfer_pricing_profits_charge`` are in ``firm_tax`` and
  ``firm_only_tax``; air passenger duty is also a consumer term of the
  ``firm_tax_incidence`` lump-sum guard.
- ``firm_alcohol_duty`` and ``firm_tobacco_duty`` are in ``firm_tax`` only, as
  VAT is: household ``alcohol_duty`` and ``tobacco_duty`` read the same rates
  on the same goods, so a rate reform must not reach ``firm_tax_change_total``.

Every new input defaults to 0, so with the inputs unset nothing moves.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2026
ALWAYS = "2015-01-01.2035-12-31"
NEW_TAXES = (
    "air_passenger_duty",
    "diverted_profits_tax",
    "unassessed_transfer_pricing_profits_charge",
    "firm_alcohol_duty",
    "firm_tobacco_duty",
)
IN_FIRM_ONLY_TAX = (
    "air_passenger_duty",
    "diverted_profits_tax",
    "unassessed_transfer_pricing_profits_charge",
)

APD_REFORM = {"gov.hmrc.air_passenger_duty.rate.band_a.reduced": {ALWAYS: 20}}
DPT_REFORM = {"gov.hmrc.diverted_profits_tax.rate": {ALWAYS: 0.5}}
UTPP_REFORM = {
    "gov.hmrc.corporation_tax.unassessed_transfer_pricing_profits.rate_uplift": {
        ALWAYS: 0.1
    }
}
ALCOHOL_REFORM = {"gov.hmrc.alcohol_duty.rates.spirits": {ALWAYS: 50}}
TOBACCO_REFORM = {"gov.hmrc.tobacco_duty.rates.hand_rolling": {ALWAYS: 1_000}}
ALL_REFORMS = {
    **APD_REFORM,
    **DPT_REFORM,
    **UTPP_REFORM,
    **ALCOHOL_REFORM,
    **TOBACCO_REFORM,
}
CONSUMER_LUMP_SUM = {
    "gov.contrib.policyengine.budget.consumer_incident_tax_change": {ALWAYS: 1}
}
CONSUMER_HALF = {
    "gov.contrib.policyengine.firm_incidence.capital": {ALWAYS: 0.5},
    "gov.contrib.policyengine.firm_incidence.consumer": {ALWAYS: 0.5},
}

# Firms that pay other firm taxes but supply none of the new inputs.
FIRMS_WITHOUT_INPUTS = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_standard_rated_supplies": {YEAR: 2_000_000},
    },
    "sole_trader": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_taxable_trading_profit": {YEAR: 60_000},
    },
}

# Firms that each supply one new base: 1,000 band A reduced passengers,
# 1 million of diverted profits, 100 litres of pure alcohol above 22% and
# 10 kg of hand-rolling tobacco.
FIRMS_WITH_INPUTS = {
    "airline": {"firm_apd_passengers_band_a_reduced": {YEAR: 1_000}},
    "multinational": {"firm_diverted_profits": {YEAR: 1_000_000}},
    "distiller": {"firm_alcohol_lpa_above_22": {YEAR: 100}},
    "tobacco_importer": {"firm_hand_rolling_tobacco_kg": {YEAR: 10}},
}


class NeutraliseNewTaxes(Reform):
    def apply(self):
        for variable in NEW_TAXES:
            self.neutralize_variable(variable)


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


# With the inputs unset


@pytest.fixture(scope="module")
def unset():
    return Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS})


@pytest.fixture(scope="module")
def unset_reform():
    return Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS}, reform=ALL_REFORMS)


@pytest.mark.parametrize("variable", NEW_TAXES)
def test_new_taxes_are_zero_with_inputs_unset(unset, variable):
    assert values(unset, variable).tolist() == [0, 0]


@pytest.mark.parametrize("total", ("firm_tax", "firm_only_tax"))
def test_totals_match_a_system_without_the_new_taxes(unset, total):
    without = Simulation(
        situation={"firms": FIRMS_WITHOUT_INPUTS}, reform=NeutraliseNewTaxes
    )
    assert values(unset, total).sum() > 0
    assert np.array_equal(values(unset, total), values(without, total))


def test_borne_tax_is_zero_with_inputs_unset(unset):
    assert values(unset, "firm_borne_tax").tolist() == [0, 0]


@pytest.mark.parametrize("total", ("firm_tax", "firm_only_tax", "firm_borne_tax"))
def test_rate_reforms_leave_totals_unchanged_with_inputs_unset(unset_reform, total):
    assert np.array_equal(
        values(unset_reform, total), values(unset_reform.baseline, total)
    )


def test_rate_reforms_leave_weighted_change_at_zero_with_inputs_unset(unset_reform):
    firms = _firms(unset_reform)
    assert firms is not None and firms.count == len(FIRMS_WITHOUT_INPUTS)
    for variable in ("firm_only_tax", "firm_borne_tax", *NEW_TAXES):
        change = _weighted_change(firms, _firms(unset_reform.baseline), variable, YEAR)
        assert change == 0, variable


# Placement, with every base supplied


@pytest.fixture(scope="module")
def supplied():
    return Simulation(situation={"firms": FIRMS_WITH_INPUTS})


def test_every_new_tax_is_paid(supplied):
    # 2026-27: band A reduced £15 (Finance Act 2025 s.74); the 2026-27 model
    # year is wholly under the new corporation tax charge at 25% + 6%
    # (Finance Act 2026 s.46); spirits and hand-rolling tobacco rates are
    # day-weighted, so only their sign is checked here.
    assert values(supplied, "air_passenger_duty").tolist() == [15_000, 0, 0, 0]
    assert values(supplied, "diverted_profits_tax").tolist() == [0, 0, 0, 0]
    assert values(supplied, "unassessed_transfer_pricing_profits_charge") == (
        pytest.approx([0, 310_000, 0, 0])
    )
    assert (values(supplied, "firm_alcohol_duty") > 0).tolist() == [
        False,
        False,
        True,
        False,
    ]
    assert (values(supplied, "firm_tobacco_duty") > 0).tolist() == [
        False,
        False,
        False,
        True,
    ]


def test_firm_tax_adds_all_five_and_firm_only_tax_three(supplied):
    every = sum(values(supplied, variable) for variable in NEW_TAXES)
    firm_only = sum(values(supplied, variable) for variable in IN_FIRM_ONLY_TAX)
    assert values(supplied, "firm_tax") == pytest.approx(every)
    assert values(supplied, "firm_only_tax") == pytest.approx(firm_only)
    assert values(supplied, "firm_borne_tax").tolist() == [0, 0, 0, 0]


def test_diverted_profits_tax_is_charged_in_2025():
    simulation = Simulation(
        situation={"firms": {"multinational": {"firm_diverted_profits": {2025: 1e6}}}}
    )
    # 2025-26: 31% (Finance Act 2021 s.8), and no new charge yet.
    assert values(simulation, "diverted_profits_tax", 2025) == pytest.approx([310_000])
    assert values(simulation, "firm_tax", 2025) == pytest.approx([310_000])
    assert values(simulation, "firm_only_tax", 2025) == pytest.approx([310_000])


# Reforms reaching firm_tax_change_total, with a dataset


def dataset(firm_columns) -> UKSingleYearDataset:
    """Two households, and one firm per new tax."""
    firm = pd.DataFrame(
        {
            "firm_id": [1, 2, 3, 4],
            "firm_weight": [5.0, 7.0, 3.0, 2.0],
            **firm_columns,
        }
    )
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [30, 50],
                "employment_income": [20_000.0, 60_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [100.0, 200.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
                "corporate_sector_wealth": [100_000.0, 200_000.0],
            }
        ),
        firm=firm,
        fiscal_year=YEAR,
    )


FIRM_COLUMNS = {
    "firm_apd_passengers_band_a_reduced": [1_000.0, 0.0, 0.0, 0.0],
    "firm_diverted_profits": [0.0, 1_000_000.0, 0.0, 0.0],
    "firm_alcohol_lpa_above_22": [0.0, 0.0, 100.0, 0.0],
    "firm_hand_rolling_tobacco_kg": [0.0, 0.0, 0.0, 10.0],
}


def test_an_apd_rate_reform_reaches_the_change_total():
    # 1,000 passengers x (£20 - £15) = £5,000, weighted by 5: £25,000.
    simulation = Microsimulation(dataset=dataset(FIRM_COLUMNS), reform=APD_REFORM)
    assert values(simulation, "firm_tax_change_total") == pytest.approx(
        [25_000, 25_000], abs=0.01
    )


def test_a_utpp_reform_reaches_the_change_total():
    # 1,000,000 x 4 more points = £40,000, weighted by 7: £280,000.
    simulation = Microsimulation(dataset=dataset(FIRM_COLUMNS), reform=UTPP_REFORM)
    assert values(simulation, "firm_tax_change_total") == pytest.approx(
        [280_000, 280_000], abs=0.01
    )


@pytest.mark.parametrize(
    "reform, variable",
    [(ALCOHOL_REFORM, "firm_alcohol_duty"), (TOBACCO_REFORM, "firm_tobacco_duty")],
    ids=["alcohol", "tobacco"],
)
def test_an_excise_rate_reform_moves_firm_tax_but_not_the_change_total(
    reform, variable
):
    simulation = Microsimulation(dataset=dataset(FIRM_COLUMNS), reform=reform)
    baseline = simulation.baseline
    change = values(simulation, variable) - values(baseline, variable)
    assert (change > 0).any()
    assert values(simulation, "firm_tax") - values(baseline, "firm_tax") == (
        pytest.approx(change)
    )
    assert np.array_equal(
        values(simulation, "firm_only_tax"), values(baseline, "firm_only_tax")
    )
    assert values(simulation, "firm_tax_change_total").tolist() == [0, 0]


# Double-counting guard


def test_an_apd_reform_with_the_consumer_lump_sum_raises():
    simulation = Microsimulation(
        dataset=dataset(FIRM_COLUMNS),
        reform={**APD_REFORM, **CONSUMER_LUMP_SUM, **CONSUMER_HALF},
    )
    with pytest.raises(ValueError, match="air passenger duty"):
        simulation.calculate("firm_tax_incidence", YEAR)


@pytest.mark.parametrize(
    "reform", [ALCOHOL_REFORM, TOBACCO_REFORM], ids=["alcohol", "tobacco"]
)
def test_an_excise_rate_reform_with_the_consumer_lump_sum_does_not_raise(reform):
    simulation = Microsimulation(
        dataset=dataset(FIRM_COLUMNS),
        reform={**reform, **CONSUMER_LUMP_SUM, **CONSUMER_HALF},
    )
    simulation.calculate("firm_tax_incidence", YEAR)
