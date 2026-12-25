"""An income entered for one home leaves the others' comparison exact."""

import numpy as np

from policyengine_uk.tests.test_guarantee_credit_shortfall import (
    simulate,
    trading_couple,
)

VARIABLES = (
    "pension_credit_income",
    "guarantee_credit_shortfall",
    "guarantee_credit",
    "is_guarantee_credit_eligible",
    "in_receipt_of_guarantee_credit",
    "housing_benefit",
    "simulated_council_tax_reduction_benunit",
)


def test_an_income_entered_for_another_home():
    couples = [
        trading_couple(profit, pension, False)
        for profit, pension in (
            (12_603.40, 3_021.88),
            (12_600.05, 3_024.26),
            (12_600.05, 3_024.27),
            (13_310.86, 2_519.59),
            (13_310.86, 2_519.58),
            (12_970, 2_761.60),
        )
    ]
    entered = (
        [{"age": 67, "state_pension": 5_000}],
        {"pension_credit_income": 9_000},
        {},
    )
    alone = simulate(couples, 2023)
    beside = simulate([entered, *couples], 2023)
    for variable in VARIABLES:
        np.testing.assert_array_equal(
            alone.calculate(variable, 2023),
            beside.calculate(variable, 2023)[1:],
            err_msg=variable,
        )
    assert beside.calculate("pension_credit_income", 2023)[0] == 9_000
