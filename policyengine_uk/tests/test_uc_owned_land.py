"""UC Regulations 2013 and NI Regulations 2016, regs 18, 46, 49 and 72."""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


def simulate(rows, year=2026):
    people, units, homes = {}, {}, {}
    for i, (region, assets, reports) in enumerate(rows):
        members = list(reports)
        for name, report in reports.items():
            people[name] = {"age": {year: 40}}
            units[name] = {
                "members": [name],
                "would_claim_uc": {year: True},
                **{key: {year: value} for key, value in report.items()},
            }
        homes[str(i)] = {
            "members": members,
            "region": {year: region},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
            **{key: {year: value} for key, value in assets.items()},
        }
    return Simulation(
        situation={"people": people, "benunits": units, "households": homes}
    )


def test_land_and_reports():
    land = {"owned_land": 10_000}
    sim = simulate(
        [
            ("LONDON", land, {"a": {}}),
            ("LONDON", {"owned_land": 20_000}, {"b": {}}),
            ("LONDON", dict(land, owned_land_secured_debt=3_000), {"c": {}}),
            ("LONDON", land, {"d": {"benunit_reported_capital": 1_000}}),
            ("LONDON", land, {"e": {"uc_reported_capital": 500}}),
            # Schedule 10: report the home separately and omit land used in trade.
            (
                "LONDON",
                {
                    "main_residence_value": 200_000,
                    "owned_land": 0,
                    "owned_land_secured_debt": 0,
                },
                {"f": {}},
            ),
            (
                "LONDON",
                dict(land, owned_land_secured_debt=12_000, savings=500),
                {"g": {}},
            ),
        ]
    )
    np.testing.assert_array_equal(
        sim.calculate("uc_assessable_capital", 2026),
        [9000.0000, 18000.0000, 6000.0000, 10000.0000, 500.0000, 0.0000, 500.0000],
    )
    # 12 months of £424.90 less 12 or 16 tariff steps of £4.35 per month.
    np.testing.assert_allclose(
        sim.calculate("universal_credit", 2026),
        [4472.4000, 0.0000, 5098.8000, 4263.6000, 5098.8000, 5098.8000, 5098.8000],
        atol=0.001,
        rtol=0,
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_shared_land(reverse):
    reports = [("a", {"uc_reported_capital": 500}), ("b", {})]
    if reverse:
        reports.reverse()
    sim = simulate(
        [
            ("WALES", {"owned_land": 10_000}, dict(reports)),
            ("SCOTLAND", {"owned_land": 2_000}, {"c": {}}),
        ]
    )
    # The override consumes one half of £9,000 without reallocating it.
    expected = {"a": 500.0000, "b": 4500.0000, "c": 1800.0000}
    np.testing.assert_array_equal(
        sim.calculate("uc_assessable_capital", 2026),
        [expected[name] for name in sim.populations["benunit"].ids],
    )


def test_tariff_and_limit():
    rows, capital, awards = [], [], []
    for region in ("LONDON", "NORTHERN_IRELAND"):
        for boundary in [0, *range(6000, 16001, 250)]:
            for penny in (-1, 0, 1):
                # £20,000 less 10% leaves £18,000 before secured debt.
                net = boundary * 100 + penny
                assets = {
                    "owned_land": 20_000,
                    "owned_land_secured_debt": (1_800_000 - net) / 100,
                }
                rows.append((region, assets, {f"p{len(rows)}": {}}))
                capital.append(max(0, net) / 100)
                steps = max(0, (net - 600_000 + 24_999) // 25_000)
                awards.append(
                    0.0000 if net > 1_600_000 else 12 * (424.9000 - 4.3500 * steps)
                )
    sim = simulate(rows)
    np.testing.assert_allclose(
        sim.calculate("uc_assessable_capital", 2026), capital, atol=0.001, rtol=0
    )
    np.testing.assert_allclose(
        sim.calculate("universal_credit", 2026), awards, atol=0.001, rtol=0
    )
