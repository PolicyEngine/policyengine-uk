"""Customs duty in the firm totals.

firm_customs_duty is a term of firm_tax and firm_only_tax, and not of
firm_borne_tax or the consumer terms of the firm_tax_incidence lump-sum guard.
An importer that supplies £1,000 of duty at standard rates and £300 at other
rates pays £1,300 more in both totals than a twin that supplies none; a firm
with only £700 at other rates pays £700 more. A standard rate scale of 0.9
cuts the weighted change by 5 x £1,000 x 0.1 = £500, from the importer alone.
With both inputs unset, the scale moves nothing.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_incidence import (
    _consumer_terms_changed,
)

YEAR = 2026
ALWAYS = "2010-01-01.2035-12-31"
TAX = "firm_customs_duty"
STANDARD = "firm_customs_duty_at_standard_rates"
OTHER = "firm_customs_duty_at_other_rates"
SCALE = "gov.contrib.policyengine.firm.customs.standard_rate_scale"
TOTALS = ("firm_tax", "firm_only_tax")

# The same other inputs for every firm, so the totals differ by customs only.
BASE = {
    "firm_taxable_trading_profit": {YEAR: 1_000_000},
    "firm_paybill": {YEAR: 400_000},
    "firm_employees": {YEAR: 10},
}
FIRMS = {
    "importer": {
        **BASE,
        STANDARD: {YEAR: 1_000},
        OTHER: {YEAR: 300},
        "firm_weight": {YEAR: 5},
    },
    "other_only": {**BASE, OTHER: {YEAR: 700}, "firm_weight": {YEAR: 2}},
    "twin": {**BASE, "firm_weight": {YEAR: 1}},
}


def values(simulation, variable):
    return np.asarray(simulation.calculate(variable, YEAR), dtype=float)


@pytest.fixture(scope="module")
def scaled():
    return Simulation(situation={"firms": FIRMS}, reform={SCALE: {ALWAYS: 0.9}})


@pytest.fixture(scope="module")
def unset():
    return Simulation(
        situation={"firms": {"twin": FIRMS["twin"]}}, reform={SCALE: {ALWAYS: 0.9}}
    )


def test_customs_duty_is_a_term_of_both_totals_only(scaled):
    variables = scaled.tax_benefit_system.variables
    for total in TOTALS:
        assert TAX in variables[total].adds, total
    assert TAX not in variables["firm_borne_tax"].adds


@pytest.mark.parametrize("total", TOTALS)
def test_each_total_rises_by_the_duty(scaled, total):
    importer, other_only, twin = values(scaled.baseline, total)
    assert twin > 0
    assert importer - twin == pytest.approx(1_300, abs=0.01)
    assert other_only - twin == pytest.approx(700, abs=0.01)


@pytest.mark.parametrize("variable", (TAX, "firm_only_tax", "firm_tax"))
def test_a_scale_of_0_9_moves_the_weighted_change_by_minus_500(scaled, variable):
    change = _weighted_change(_firms(scaled), _firms(scaled.baseline), variable, YEAR)
    assert change == pytest.approx(-500, abs=0.01)


def test_the_scale_is_not_a_consumer_term(scaled):
    assert not _consumer_terms_changed(scaled, YEAR)


def test_a_scale_reform_changes_nothing_with_the_inputs_unset(unset):
    assert values(unset, TAX).tolist() == [0]
    for variable in (TAX, *TOTALS, "firm_borne_tax"):
        assert np.array_equal(values(unset, variable), values(unset.baseline, variable))
