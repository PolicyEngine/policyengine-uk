import pandas as pd

from policyengine_uk.utils.compare import compare_simulations


def test_comparison_keeps_one_column_per_variable_and_simulation():
    class Scenario:
        def __init__(self, index, pay, tax):
            self.data = pd.DataFrame({"pay": pay, "pay_tax": tax}, index=index)

        def calculate_dataframe(self, variables, year):
            assert year == 2025
            return self.data[variables]

    baseline = Scenario([3, 8], [100, 0], [20, 0])
    reform = Scenario([8, 3], [50, -10], [5, 0])
    expected = pd.DataFrame(
        {
            "pay_baseline": [100, 0],
            "pay_reform": [-10, 50],
            "pay_tax_baseline": [20, 0],
            "pay_tax_reform": [0, 5],
        }
    )
    pd.testing.assert_frame_equal(
        compare_simulations(
            [baseline, reform], ["baseline", "reform"], 2025, ["pay", "pay_tax"]
        ),
        expected,
    )
