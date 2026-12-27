import pytest

from policyengine_uk import Simulation


def test_pension_entered_for_2034_in_2040():
    simulation = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {2034: 65, 2040: 71},
                    "private_pension_income": {2034: 10_000},
                }
            },
            "benunits": {"family": {"members": ["adult"]}},
            "households": {"home": {"members": ["adult"]}},
        }
    )

    # 2034 RPI for the first rise, then 2035–39 RPI. The model rounds
    # each annual index level to five decimals before taking the ratio.
    expected = 10_000 * 1.0234 * 1.0239**5
    pension = simulation.calculate("private_pension_income", 2040)[0]
    assert float(pension) == pytest.approx(expected, abs=0.20)
