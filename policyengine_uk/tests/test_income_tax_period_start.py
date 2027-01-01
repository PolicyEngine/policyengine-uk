import numpy as np
import pytest
from policyengine_core.periods import period
from test_gift_aid_charge import simulate

from policyengine_uk.utils.income_tax import (
    dividend_tax_credit_on_taxed_dividends,
    starting_rate_limit_used_by_relief_at_source,
)


@pytest.mark.parametrize("start", ["2026", "year:2026-04", "year:2026-07"])
@pytest.mark.parametrize("paid", [0, 10_000])
def test_net_income_over_a_non_calendar_year(start, paid):
    facts = dict(age=40, employment_income=80_000, personal_pension_contributions=paid)
    sim = simulate(start, [[facts]], "NORTH_WEST")
    assert np.isfinite(sim.calculate("household_net_income", start)).all()
    # All of the contribution comes off taxable wages in the model.
    hidden = starting_rate_limit_used_by_relief_at_source(
        sim.populations["person"], period(start)
    )
    np.testing.assert_allclose(hidden, [paid], atol=0.001, rtol=0)


@pytest.mark.parametrize("as_text", [False, True])
@pytest.mark.parametrize("start", ["2015", "year:2015-04", "year:2015-07"])
def test_dividend_credit_over_a_non_calendar_year(start, as_text):
    # Wages use the whole allowance. ITTOIA 2005 s. 397 gives £4,500 / 9.
    sim = simulate(start, [[dict(employment_income=20_000, dividend_income=4_500)]])
    credit = dividend_tax_credit_on_taxed_dividends(
        sim.populations["person"], start if as_text else period(start)
    )
    np.testing.assert_allclose(credit, [500.0000], atol=0.001, rtol=0)
