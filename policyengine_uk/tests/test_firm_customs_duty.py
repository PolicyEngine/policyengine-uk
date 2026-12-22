"""Customs duty, paid by the firm as the person liable to import duty.

firm_customs_duty is the duty the firm supplies as paid at standard tariff
rates, times gov.contrib.policyengine.firm.customs.standard_rate_scale, plus
the duty it supplies as paid at other rates, each floored at 0. Both inputs
default to 0, so with them unset the duty is 0 in every year. A scale of 0.9
cuts only the standard-rate duty. The rule starts in 2021-22: years before
give 0, 2020-21 included, as the Act applied for only part of it.

These tests do not read firm_tax, firm_only_tax or firm_tax_change_total, so
they hold whether or not firm_customs_duty has been added to the totals.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2026
YEARS = range(2016, 2029)
ALWAYS = "2010-01-01.2035-12-31"
SCALE = "gov.contrib.policyengine.firm.customs.standard_rate_scale"
STANDARD = "firm_customs_duty_at_standard_rates"
OTHER = "firm_customs_duty_at_other_rates"

# Firms that pay other firm taxes but supply no customs duty.
FIRMS_WITHOUT_INPUTS = {
    "company": {
        "firm_taxable_trading_profit": {year: 1_000_000 for year in YEARS},
        "firm_paybill": {year: 400_000 for year in YEARS},
        "firm_employees": {year: 10 for year in YEARS},
        "firm_standard_rated_supplies": {year: 2_000_000 for year in YEARS},
    },
    "landfill_operator": {
        "firm_landfill_tonnes_standard_rate": {year: 1_000 for year in YEARS},
    },
}

# Distinct amounts, so a scale applied to the wrong input gives the wrong
# answer.
FIRMS_WITH_INPUTS = {
    "both": {STANDARD: {YEAR: 1_000}, OTHER: {YEAR: 300}},
    "standard_only": {STANDARD: {YEAR: 2_000}},
    "other_only": {OTHER: {YEAR: 700}},
    "none": {},
}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


@pytest.fixture(scope="module")
def unset():
    return Simulation(situation={"firms": FIRMS_WITHOUT_INPUTS})


@pytest.mark.parametrize("year", YEARS)
def test_duty_is_zero_with_inputs_unset(unset, year):
    assert values(unset, "firm_customs_duty", year).tolist() == [0, 0]


@pytest.fixture(scope="module")
def scaled():
    return Simulation(
        situation={"firms": FIRMS_WITH_INPUTS}, reform={SCALE: {ALWAYS: 0.9}}
    )


def test_baseline_adds_both_inputs(scaled):
    # 1,000 + 300; 2,000 + 0; 0 + 700; 0.
    assert values(scaled.baseline, "firm_customs_duty") == pytest.approx(
        [1_300, 2_000, 700, 0]
    )


def test_scale_cuts_only_standard_rate_duty(scaled):
    # 1,000 x 0.9 + 300; 2,000 x 0.9 + 0; 0 x 0.9 + 700; 0.
    assert values(scaled, "firm_customs_duty") == pytest.approx([1_200, 1_800, 700, 0])


@pytest.mark.parametrize("variable", (STANDARD, OTHER))
def test_scale_leaves_the_inputs_unchanged(scaled, variable):
    assert np.array_equal(values(scaled, variable), values(scaled.baseline, variable))


def test_scale_leaves_unset_firms_at_zero():
    simulation = Simulation(
        situation={"firms": FIRMS_WITHOUT_INPUTS}, reform={SCALE: {ALWAYS: 0.9}}
    )
    for year in YEARS:
        assert values(simulation, "firm_customs_duty", year).tolist() == [0, 0]


def test_negative_inputs_count_as_zero():
    simulation = Simulation(
        situation={
            "firms": {
                "negative_standard": {STANDARD: {YEAR: -1_000}, OTHER: {YEAR: 300}},
                "negative_other": {STANDARD: {YEAR: 1_000}, OTHER: {YEAR: -300}},
                "both_negative": {STANDARD: {YEAR: -1_000}, OTHER: {YEAR: -300}},
            }
        }
    )
    # max(-1,000, 0) + 300; 1,000 + max(-300, 0); 0.
    assert values(simulation, "firm_customs_duty") == pytest.approx([300, 1_000, 0])


# Start year


@pytest.fixture(scope="module")
def around_start():
    amounts = {STANDARD: {2020: 1_000, 2021: 1_000}, OTHER: {2020: 300, 2021: 300}}
    return Simulation(
        situation={"firms": {"importer": amounts}}, reform={SCALE: {ALWAYS: 0.9}}
    )


def test_supplied_duty_gives_zero_in_2020(around_start):
    for simulation in (around_start, around_start.baseline):
        assert values(simulation, "firm_customs_duty", 2020).tolist() == [0]


def test_supplied_duty_counts_from_2021(around_start):
    # 1,000 x 1 + 300.
    assert values(around_start.baseline, "firm_customs_duty", 2021) == (
        pytest.approx([1_300])
    )


def test_scale_reform_moves_2021_and_not_2020(around_start):
    change = {
        year: values(around_start, "firm_customs_duty", year)
        - values(around_start.baseline, "firm_customs_duty", year)
        for year in (2020, 2021)
    }
    # 2020: 0 - 0. 2021: 1,000 x (0.9 - 1) = -100.
    assert change[2020].tolist() == [0]
    assert change[2021] == pytest.approx([-100])
