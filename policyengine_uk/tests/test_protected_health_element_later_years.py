"""Universal Credit Act 2025 s. 2 keeps both regulation 36 rows."""

import pytest

from policyengine_uk import Scenario, Simulation


def claimant(new_rate, scenario=None):
    years = (2029, 2032, 2033, 2074)
    return Simulation(
        scenario=scenario,
        situation={
            "people": {
                "p": {
                    "age": {year: 40 for year in years},
                    "uc_limited_capability_for_WRA": {year: True for year in years},
                }
            },
            "benunits": {
                "b": {
                    "members": ["p"],
                    "uc_receives_new_claimant_health_element": {
                        year: new_rate for year in years
                    },
                }
            },
            "households": {"h": {"members": ["p"]}},
        },
    )


@pytest.mark.parametrize("new_rate", [False, True])
def test_both_rates_through_last_projected_index(new_rate):
    sim = claimant(new_rate)
    # Section 4: each year take the largest shortfall over the four
    # allowances after CPI, or keep the old rate if higher. From £429.80
    # this gives £442.103151, £454.264403 and £460.804332. Section 3
    # freezes the other row. Use the same projected index for both.
    monthly = 217.26 if new_rate else 460.8043321372
    for year, index in (
        (2074, 4.3205445758),  # Ask for the last year first.
        (2029, 1.768807584),
        (2032, 1.8807542338),
        (2033, 1.9183695205),
    ):
        expected = monthly * 12 * index / 1.768807584
        assert sim.calculate("uc_LCWRA_element", year)[0] == pytest.approx(
            expected, abs=0.01
        )


@pytest.mark.parametrize(
    "new_rate, row, monthly",
    [(False, "protected", 550), (True, "new_claimant", 300)],
)
def test_later_rate_reform(new_rate, row, monthly):
    path = f"gov.dwp.universal_credit.rebalancing.{row}_health_element"
    scenario = Scenario(parameter_changes={path: {"2033": monthly}})
    # A severe conditions criteria claimant uses the protected row even
    # on a new claim. The input describes the rate, not the claim date.
    sim = claimant(new_rate, scenario)
    assert sim.calculate("uc_LCWRA_element", 2033)[0] == pytest.approx(
        monthly * 12, abs=0.01
    )
