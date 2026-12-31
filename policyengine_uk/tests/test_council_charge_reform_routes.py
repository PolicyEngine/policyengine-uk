import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.scenario import Scenario

AMOUNTS = "gov.local_authorities.council_tax.band_d.amounts."
LIMIT = "gov.contrib.scotland.council_tax_growth_limit."
GROWTH = "gov.economic_assumptions.yoy_growth.obr.council_tax.england"


def adult(reform=None, scotland=False):
    def annual(value):
        return dict.fromkeys(range(2026, 2031), value)

    return Simulation(
        situation={
            "people": {"p": {"age": annual(35 if scotland else 40)}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "region": annual("SCOTLAND" if scotland else "SOUTH_EAST"),
                    "local_authority": annual(
                        "CITY_OF_EDINBURGH" if scotland else "MAIDSTONE"
                    ),
                    "council_tax_band": annual("H" if scotland else "D"),
                }
            },
        },
        reform=reform,
    )


@pytest.mark.parametrize("route", ["construction", "scenario", "explicit"])
@pytest.mark.parametrize(
    "year,amount,following",
    [
        # £2,502.59 × 1.0524/1.0013, then × 1.0561/1.0017 × 1.0555/1.0021.
        (2026, 2600, 2630.31),
        (2028, 2700, 2920.93),
    ],
)
def test_maidstone_charge_year(route, year, amount, following):
    key = f"year:{year}:1" if route == "explicit" else str(year)
    change = {AMOUNTS + "MAIDSTONE": {key: amount}}
    sim = adult(change if route == "construction" else None)
    if route != "construction":
        Scenario.from_reform(change).apply(sim)
    assert sim.calculate("simulated_council_tax", year)[0] == amount
    assert sim.calculate("simulated_council_tax_less_discounts", year)[0] == (
        amount * 0.75
    )
    assert sim.calculate("simulated_council_tax", year + 1)[0] == pytest.approx(
        following, abs=0.001
    )


def test_edinburgh_late_bare_year():
    sim = adult({"gov.contrib.scotland.high_value_council_tax.in_effect": True}, True)
    sim.set_input("tenure_type", 2028, ["OWNED_OUTRIGHT"])
    sim.set_input("main_residence_value", 2028, [3000000])
    Scenario.from_reform({AMOUNTS + "CITY_OF_EDINBURGH": {"2028": 1626.05}}).apply(sim)
    # Band J less rounded H = £1,626.05 × 1666/360 - £3,983.82.
    assert sim.calculate("scottish_high_value_council_tax", 2028)[0] == pytest.approx(
        3541.1781, abs=0.001
    )


@pytest.mark.parametrize(
    "reform,scotland,previous",
    [
        # The 2027 projections use £2,502.59 × 1.0524/1.0013 and
        # £1,626.05 × 1.0386/1.0013 before the factor falls to zero.
        ({GROWTH: {"2028": -1}}, False, 2630.31),
        (
            {LIMIT + "in_effect": {"2028": True}, LIMIT + "maximum_bill_growth": -1},
            True,
            1686.62,
        ),
    ],
)
def test_zero_growth_factor(reform, scotland, previous):
    sim = adult(reform, scotland)
    assert sim.calculate("council_tax_band_d_amount", 2027)[0] == pytest.approx(
        previous, abs=0.001
    )
    for year in (2028, 2029, 2030):
        assert sim.calculate("council_tax_band_d_amount", year)[0] == 0
        assert sim.calculate("simulated_council_tax", year)[0] == 0
