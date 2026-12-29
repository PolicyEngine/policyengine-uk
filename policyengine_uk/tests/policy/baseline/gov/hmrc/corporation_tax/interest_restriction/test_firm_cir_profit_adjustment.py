"""The corporate interest restriction's change from baseline.

With firm_profit_before_interest_restriction false (the default), the
supplied profit is already after the restriction, so firm_cir_profit_adjustment
adds only the change in disallowed less reactivated interest from the baseline,
firm by firm. That needs a simulation built from data, so these tests build a
three-firm dataset.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation
from policyengine_uk.data import UKSingleYearDataset

YEAR = 2026
FAR_FUTURE = "2020-01-01.2035-12-31"
FIXED_RATIO_40 = {
    "gov.hmrc.corporation_tax.interest_restriction.fixed_ratio": {FAR_FUTURE: 0.4}
}
MAIN_RATE_30 = {"gov.hmrc.corporation_tax.main_rate": {FAR_FUTURE: 0.3}}


def dataset(
    firm_columns=None, profit_before_restriction=(False, False, False)
) -> UKSingleYearDataset:
    """Three firms, each with 10,000,000 of net tax-interest expense and a
    fixed ratio debt cap of 50,000,000: a company with 20,000,000 of
    tax-EBITDA (30% is 6,000,000, so 4,000,000 is disallowed), a company with
    30,000,000 (9,000,000; 1,000,000 disallowed) and a sole trader, outside
    corporation tax."""
    firm = pd.DataFrame(
        {
            "firm_id": [1, 2, 3],
            "firm_weight": [5.0, 7.0, 3.0],
            "firm_legal_form": ["COMPANY", "COMPANY", "SOLE_TRADER"],
            "firm_taxable_trading_profit": [30_000_000.0] * 3,
            "firm_cir_net_tax_interest_expense": [10_000_000.0] * 3,
            "firm_cir_tax_ebitda": [20_000_000.0, 30_000_000.0, 20_000_000.0],
            "firm_cir_fixed_ratio_debt_cap": [50_000_000.0] * 3,
            "firm_profit_before_interest_restriction": list(profit_before_restriction),
            **(firm_columns or {}),
        }
    )
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_benunit_id": [1],
                "person_household_id": [1],
                "age": [30],
                "employment_income": [20_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1]}),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "household_weight": [100.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
            }
        ),
        firm=firm,
        fiscal_year=YEAR,
    )


def values(simulation, variable):
    return np.asarray(simulation.calculate(variable, YEAR), dtype=float).tolist()


@pytest.mark.parametrize("reform", [None, MAIN_RATE_30], ids=["no_reform", "main_rate"])
def test_no_change_without_a_change_to_the_restriction(reform):
    simulation = Microsimulation(dataset=dataset(), reform=reform)
    # The disallowance is there, but the supplied profit already has it.
    assert values(simulation, "firm_cir_disallowed_interest") == [
        4_000_000,
        1_000_000,
        0,
    ]
    assert values(simulation, "firm_cir_profit_adjustment") == [0, 0, 0]


def test_a_higher_fixed_ratio_moves_only_the_change():
    simulation = Microsimulation(dataset=dataset(), reform=FIXED_RATIO_40)
    # 40% x 20,000,000 = 8,000,000: 2,000,000 disallowed, 2,000,000 less than
    # the baseline's 4,000,000. 40% x 30,000,000 = 12,000,000: nothing
    # disallowed, 1,000,000 less. The sole trader has no restriction.
    assert values(simulation, "firm_cir_disallowed_interest") == [2_000_000, 0, 0]
    assert values(simulation.baseline, "firm_cir_profit_adjustment") == [0, 0, 0]
    assert values(simulation, "firm_cir_profit_adjustment") == [
        -2_000_000,
        -1_000_000,
        0,
    ]


def test_profit_before_the_restriction_adds_the_full_disallowance():
    simulation = Microsimulation(
        dataset=dataset(profit_before_restriction=(True, False, True)),
        reform=FIXED_RATIO_40,
    )
    # The first firm's profit is before the restriction: all of the reform's
    # 2,000,000 is added (the baseline's 4,000,000 in the baseline). The
    # second adds only the change.
    assert values(simulation, "firm_cir_profit_adjustment") == [
        2_000_000,
        -1_000_000,
        0,
    ]
    assert values(simulation.baseline, "firm_cir_profit_adjustment") == [
        4_000_000,
        0,
        0,
    ]


def baseline_with_other_firm_ids(firm_columns):
    simulation = Microsimulation(dataset=dataset(firm_columns), reform=FIXED_RATIO_40)
    other = Microsimulation(dataset=dataset(firm_columns))
    firms = other.populations["firm"]
    firms.ids = np.asarray(firms.ids) + 100
    simulation.baseline = other
    return simulation


def test_without_interest_inputs_the_baseline_firms_are_not_read():
    """Unset interest inputs give 0 even against a baseline whose firms do
    not match; with them, the mismatch raises."""
    no_interest = {"firm_cir_net_tax_interest_expense": [0.0] * 3}
    simulation = baseline_with_other_firm_ids(no_interest)
    assert values(simulation, "firm_cir_profit_adjustment") == [0, 0, 0]
    with pytest.raises(ValueError):
        baseline_with_other_firm_ids({}).calculate("firm_cir_profit_adjustment", YEAR)
