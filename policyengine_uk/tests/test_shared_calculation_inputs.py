import numpy as np
import pytest

from policyengine_core import periods
from policyengine_uk import Simulation
from policyengine_uk.utils.shared_calculations import shared_calculation


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize(
    "variable, new_value",
    [("employment_income", 10_000), ("private_pension_income", 0)],
)
def test_shared_tax_survives_reused_arrays(variable, new_value):
    sim = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2026: 70},
                    "employment_income": {2026: 5_000},
                    "private_pension_income": {2026: 22_570},
                }
            },
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "region": {2026: "LONDON"}}},
        }
    )
    period = periods.period(2026)
    inputs = {
        "employment_income": np.array([0], dtype=np.float32),
        "private_pension_income": np.array([22_570], dtype=np.float32),
    }
    equal_inputs = {name: values.copy() for name, values in inputs.items()}
    with shared_calculation(sim, period, inputs) as first:
        pass
    inputs[variable][:] = new_value
    with shared_calculation(sim, period, equal_inputs) as second:
        assert second is first
        # ITA 2007 ss 35 and 10, FA 2026 s 2: (22,570 - 12,570) x 20%.
        tax = second.calculate("income_tax", period)
        assert tax[0] == pytest.approx(2_000, abs=0.01)


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("order", [("a", "b"), ("b", "a")])
def test_shared_inputs_keep_person_order_across_households(order):
    names = (*order, "c")
    sim = Simulation(
        situation={
            "people": {
                name: {"age": {2026: 70}, "employment_income": {2026: 0}}
                for name in names
            },
            "benunits": {"pair": {"members": list(order)}, "one": {"members": ["c"]}},
            "households": {"h": {"members": list(order)}, "other": {"members": ["c"]}},
        }
    )
    period = periods.period(2026)
    wages = {"a": 0, "b": 100, "c": 200}
    expected = np.array([wages[name] for name in names], dtype=np.float32)
    values = expected.copy()
    with shared_calculation(sim, period, {"employment_income": values}) as branch:
        values.fill(999)
        np.testing.assert_array_equal(
            branch.calculate("employment_income", period), expected, strict=True
        )
