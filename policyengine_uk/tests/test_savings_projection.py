"""Capital follows the listed GDP growth per person, without rounding levels."""

import pytest

from policyengine_uk import Simulation


def household(year, amounts, region="NORTH_WEST", **kwargs):
    return Simulation(
        situation={
            "people": {"p": {"age": {year: 40}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "region": {year: region},
                    "savings": amounts,
                }
            },
        },
        **kwargs,
    )


@pytest.mark.parametrize(
    "year,region,balance,award",
    [
        # UC Regulations 2013 regs 18, 36 and 72. At 4% growth,
        # £15,999.9944 is within the limit and attracts 40 tariff steps.
        (2026, "NORTH_WEST", 15_384.61, 12 * (424.90 - 40 * 4.35)),
        # At 9.97% growth, £16,000.008171 exceeds the limit and
        # £13,750.010974 attracts 32 steps, including the partial one.
        (2022, "NORTH_WEST", 14_549.43, 0),
        (2022, "SCOTLAND", 12_503.42, 12 * (334.91 - 32 * 4.35)),
    ],
)
def test_projected_savings_at_uc_limits(year, region, balance, award):
    sim = household(year, {year - 1: balance}, region)
    assert sim.calculate("universal_credit", year)[0] == pytest.approx(award, abs=0.01)


def test_savings_follow_gdp_reforms():
    from policyengine_uk.model_api import Scenario

    root = "gov.economic_assumptions"
    growth = f"{root}.yoy_growth.obr.per_capita.gdp"
    index = f"{root}.indices.obr.per_capita.gdp"
    for changes in (
        {growth: {"2026": 0.075}},
        {index: {"2025": 2, "2026": 2.15}},
    ):
        sim = household(
            2026, {2025: 10_000}, scenario=Scenario(parameter_changes=changes)
        )
        assert sim.calculate("savings", 2026)[0] == pytest.approx(10_750, abs=0.01)


def test_compounded_savings():
    from decimal import Decimal

    expected = Decimal(10_000)
    for rate in ("1.0462", "1.04", "1.031", "1.0344", "1.036", "1.0343"):
        expected *= Decimal(rate)
    sim = household(2030, {2024: 10_000})
    assert sim.calculate("savings", 2030)[0] == pytest.approx(float(expected), abs=0.01)


@pytest.mark.parametrize("reverse", [False, True])
def test_same_year_savings_and_reported_capital(reverse):
    import numpy as np

    balances = [0, 5999.99, 6000, 6000.01, 15999.99, 16000, 16000.01]
    people, units, homes = {}, {}, {}
    for i, amount in enumerate(balances):
        members = [f"a{i}", f"b{i}"]
        if reverse:
            members.reverse()
        for member in members:
            people[member] = {"age": {2026: 40}}
        units[str(i)] = {
            "members": members,
            "benunit_reported_capital": {2026: -1},
            "uc_reported_capital": {2026: -1},
        }
        homes[str(i)] = {"members": members, "savings": {2026: amount}}
    sim = Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )
    np.testing.assert_array_equal(sim.calculate("savings", 2026), np.float32(balances))
    # Joint claimants aged 25 or over, UC Regulations 18, 36 and 72.
    awards = [12 * (666.97 - n * 4.35) for n in (0, 0, 0, 1, 40, 40)] + [0]
    np.testing.assert_allclose(
        sim.calculate("universal_credit", 2026), awards, rtol=0, atol=0.01
    )


@pytest.mark.parametrize("kind", ["cash_isa_balance", "stocks_and_shares_isa_balance"])
def test_isas_at_the_upper_limit_project_like_savings(kind):
    # Regulation 46 counts them as capital, as it does savings.
    sim = Simulation(
        situation={
            "people": {"p": {"age": {2026: 40}, kind: {2025: 15_384.61}}},
            "benunits": {"b": {"members": ["p"]}},
            "households": {"h": {"members": ["p"]}},
        }
    )
    award = 12 * (424.90 - 40 * 4.35)
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(award, abs=0.01)


def test_reported_capital_projects_like_savings_at_the_limit():
    # A family's reported capital takes the place of its savings.
    balance = {2025: 15_384.61}
    sim = Simulation(
        situation={
            "people": {"p": {"age": {2026: 40}}},
            "benunits": {"b": {"members": ["p"], "benunit_reported_capital": balance}},
            "households": {
                "h": {
                    "members": ["p"],
                    "savings": balance,
                    "gross_financial_wealth": balance,
                    "net_financial_wealth": balance,
                }
            },
        }
    )
    for variable in (
        "savings",
        "benunit_reported_capital",
        "gross_financial_wealth",
        "net_financial_wealth",
        "uc_assessable_capital",
    ):
        assert sim.calculate(variable, 2026)[0] == pytest.approx(15_999.99, abs=0.006)
    award = 12 * (424.90 - 40 * 4.35)
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(award, abs=0.01)
