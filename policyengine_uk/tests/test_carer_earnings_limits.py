import numpy as np
import pytest

from policyengine_uk import Simulation


pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")

YEAR = 2026
FULL_AWARD = np.float32(4_495.40)
PROGRAMMES = {
    "ENGLAND": ("carers_allowance", "gov.dwp.carers_allowance"),
    "SCOTLAND": (
        "carer_support_payment",
        "gov.social_security_scotland.carer_support_payment",
    ),
}


def _simulation(country, earnings, **parameters):
    programme, prefix = PROGRAMMES[country]
    names = [f"carer{i}" for i in range(len(earnings))]
    simulation = Simulation(
        situation={
            "people": {
                name: {"age": {YEAR: 45}, "care_hours": {YEAR: 40}} for name in names
            },
            "benunits": {name: {"members": [name]} for name in names},
            "households": {
                name: {"members": [name], "country": {YEAR: country}} for name in names
            },
        },
        reform={
            f"{prefix}.{key}": {str(YEAR): value} for key, value in parameters.items()
        }
        or None,
    )
    simulation.set_input("carers_allowance_earnings", YEAR, earnings)
    return simulation, programme


@pytest.mark.parametrize("country", PROGRAMMES)
def test_fractional_limit_just_below_weekly_earnings(country):
    # After weekly flooring the amounts are £204.10 and £204.11.
    # The second exceeds the limit by exactly £0.000000001.
    simulation, programme = _simulation(
        country, [10_613.71, 10_613.72], earnings_limit=204.109999999
    )
    np.testing.assert_array_equal(
        simulation.calculate(programme, YEAR), [FULL_AWARD, 0]
    )
    if country == "ENGLAND":
        excess = simulation.calculate(
            "carers_allowance_weekly_earnings_above_limit", YEAR
        )
        np.testing.assert_array_equal(excess, np.array([0, 1e-9], dtype=np.float32))


def test_scottish_fractional_quantum_at_exact_grid_boundary():
    # 5832 × £0.035 = £204.12, reached at £10,614.24 a year.
    # 5833 × £0.035 = £204.155, reached at £10,616.06 a year.
    simulation, programme = _simulation(
        "SCOTLAND",
        [10_614.24, 10_614.25, 10_616.05, 10_616.06],
        earnings_limit=204.12,
        earnings_rounding_precision=0.035,
    )
    np.testing.assert_array_equal(
        simulation.calculate(programme, YEAR), [FULL_AWARD, FULL_AWARD, FULL_AWARD, 0]
    )


@pytest.mark.parametrize("country", PROGRAMMES)
def test_reformed_exact_weekly_limit_is_inclusive(country):
    # 52 × £204.11 = £10,613.72. Another 52p is 1p a week over the limit.
    simulation, programme = _simulation(
        country, [10_613.72, 10_614.24], earnings_limit=204.11
    )
    np.testing.assert_array_equal(
        simulation.calculate(programme, YEAR), [FULL_AWARD, 0]
    )


@pytest.mark.parametrize("country", PROGRAMMES)
def test_default_weekly_limit_and_penny_grid(country):
    # 52 × £204.01 = £10,608.52, the first excluded amount.
    simulation, programme = _simulation(country, [10_608, 10_608.51, 10_608.52])
    np.testing.assert_array_equal(
        simulation.calculate(programme, YEAR), [FULL_AWARD, FULL_AWARD, 0]
    )


def test_scottish_zero_quantum_uses_unrounded_weekly_earnings():
    # Without rounding, £10,613.73 is over even though it is less than a penny
    # a week above the inclusive limit of £204.11.
    simulation, programme = _simulation(
        "SCOTLAND",
        [10_613.71, 10_613.72, 10_613.73],
        earnings_limit=204.11,
        earnings_rounding_precision=0,
    )
    np.testing.assert_array_equal(
        simulation.calculate(programme, YEAR), [FULL_AWARD, FULL_AWARD, 0]
    )


def test_gb_limit_at_upper_half_penny():
    # The weekly amounts are £204.11 and £204.12. The second exceeds the
    # £204.115 limit by half a penny.
    simulation, programme = _simulation(
        "ENGLAND", [10_614.23, 10_614.24], earnings_limit=204.115
    )
    np.testing.assert_array_equal(
        simulation.calculate(programme, YEAR), [FULL_AWARD, 0]
    )
    excess = simulation.calculate("carers_allowance_weekly_earnings_above_limit", YEAR)
    np.testing.assert_array_equal(excess, np.array([0, 0.005], dtype=np.float32))
