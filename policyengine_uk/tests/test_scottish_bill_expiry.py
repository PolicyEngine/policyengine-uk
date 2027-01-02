from types import SimpleNamespace

import pandas as pd
import pytest
from policyengine_core.periods import instant

from policyengine_uk import Simulation, parameters
from policyengine_uk.data.economic_assumptions import (
    _reform_names_charge,
    uprate_council_tax,
)

TAX = "gov.local_authorities.council_tax."


def homes(year, councils, bands, bills, reverse=False):
    ids = list(range(len(bills)))
    people = pd.DataFrame(
        {
            "person_household_id": ids * 2,
            "council_tax_benefit_reported": [v / 2 for v in bills] + [0.0] * len(ids),
        }
    )
    return SimpleNamespace(
        time_period=str(year),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "region": "SCOTLAND",
                "local_authority": councils,
                "council_tax_band": bands,
                "has_council_tax_disabled_band_reduction": False,
                "council_tax": bills,
            }
        ),
        person=people.iloc[::-1] if reverse else people,
    )


def step(old, p, **changes):
    new = SimpleNamespace(
        time_period=str(int(old.time_period) + 1),
        household=old.household.assign(**changes),
        person=old.person.copy(),
    )
    uprate_council_tax(new, old, p)
    assert set(new.household) == set(old.household)
    return new


@pytest.fixture(scope="module")
def reform():
    return Simulation(
        reform={
            TAX + "band_d.amounts.GLASGOW_CITY": {"2026": 0},
            TAX + "band_ratios.scotland.H": {"2026": 3},
        },
        situation={"people": {"p": {"age": {2026: 35}}}},
    ).tax_benefit_system.parameters


def test_publications_end_before_projection(reform):
    amount = reform.gov.local_authorities.council_tax.band_d.amounts.GLASGOW_CITY
    assert amount.metadata["published_years"] == [2026, 2025, 2024, 2023, 2022]


@pytest.mark.parametrize("reverse", [False, True])
def test_last_published_year(reform, reverse):
    old = homes(
        2025,
        ["CITY_OF_EDINBURGH", "GLASGOW_CITY", "GLASGOW_CITY"],
        ["H", "D", "D"],
        [3830.60, 1611.00, 0.0],
        reverse,
    )
    # Local Government Finance Act 1992 ss 74 and 78. Edinburgh starts
    # at 3830.60 * 1626.05 / 1563.51, with 3 / 2.45 for 2026 alone.
    # Glasgow resumes from 1706. Both grow by 1.0386 / 1.0013 then
    # 1.0386 / 1.0017, without rounding the stored share.
    for expected in (
        [4878.1506, 0.0000, 0.0000],
        [4132.2267, 1769.5512, 0.0000],
        [4284.4471, 1834.7368, 0.0000],
    ):
        old = step(old, reform)
        assert old.household.council_tax.tolist() == pytest.approx(expected, abs=0.001)
        reports = [v / 2 for v in expected] + [0.0000] * 3
        if reverse:
            reports.reverse()
        assert old.person.council_tax_benefit_reported.tolist() == pytest.approx(
            reports, abs=0.001
        )


@pytest.mark.parametrize(
    "path,band,bill,expected",
    [
        ("band_d.amounts.ABERDEENSHIRE", "D", 1339.83, 1686.0400),
        ("band_ratios.scotland.B", "B", 1042.09, 1311.3644),
        ("disabled_band_reduction.band_a_ratio", "A", 744.35, 936.6889),
    ],
)
def test_earlier_zero(path, band, bill, expected):
    p = parameters.clone()
    p.get_child(TAX + path).update(
        start=instant("2023-01-01"), stop=instant("2023-12-31"), value=0
    )
    old = homes(2022, "ABERDEENSHIRE", band, [bill])
    old.household["has_council_tax_disabled_band_reduction"] = band == "A"
    old = step(old, p)
    assert old.household.council_tax.iloc[0] == 0.0000
    # The stored share is bill / 1339.83 (1, 7/9 or 5/9).
    for charge in (1393.4200, 1532.7600, 1686.0400):
        old = step(old, p)
        assert old.household.council_tax.iloc[0] == pytest.approx(
            bill * charge / 1339.83, abs=0.001
        )
    assert old.household.council_tax.iloc[0] == pytest.approx(expected, abs=0.001)


def test_move_during_two_zero_years():
    p = parameters.clone()
    p.gov.local_authorities.council_tax.band_d.amounts.ABERDEENSHIRE.update(
        start=instant("2023-01-01"), stop=instant("2024-12-31"), value=0
    )
    old = homes(2022, "GLASGOW_CITY", "D", [1428.00])
    old = step(old, p, local_authority="ABERDEENSHIRE", council_tax_band="B")
    assert old.household.council_tax.iloc[0] == 0.0000
    old = step(old, p)
    assert old.household.council_tax.iloc[0] == 0.0000
    # 1532.76 * 7/9, from a full Glasgow D bill.
    assert step(old, p).household.council_tax.iloc[0] == pytest.approx(
        1192.1467, abs=0.001
    )


@pytest.mark.parametrize("window", ["2025", "2025-01-01.2025-12-31"])
def test_moray_proxy(window):
    years = [2015, 2016, 2017, 2018, 2019, 2021, 2025, 2026]
    sim = Simulation(
        reform={TAX + "band_d.amounts.MORAY": {window: 0, "2019": 1200}},
        situation={
            "people": {i: {"age": dict.fromkeys(years, 40)} for i in "ab"},
            "benunits": {"b": {"members": ["a", "b"]}},
            "households": {
                "h": {
                    "members": ["a", "b"],
                    "local_authority": dict.fromkeys(years, "MORAY"),
                    "region": dict.fromkeys(years, "SCOTLAND"),
                    "council_tax_band": dict.fromkeys(years, "D"),
                }
            },
        },
    )
    # Unreformed 2025 proxy, except where the earlier year itself is named.
    expected = {2019: 1200.0000, 2025: 0.0000, 2026: 1731.1400}
    for year in years:
        bill = sim.calculate("simulated_council_tax_less_discounts", year)[0]
        assert bill == pytest.approx(expected.get(year, 1573.7600), abs=0.001)


def named_charges(charges):
    return Simulation(
        reform={TAX + f"band_d.amounts.{k}": v for k, v in charges.items()},
        situation={"people": {"p": {"age": {2026: 35}}}},
    ).tax_benefit_system.parameters


@pytest.mark.parametrize("reverse", [False, True])
def test_named_charge_before_the_first_publication(reverse):
    p = named_charges({"CITY_OF_EDINBURGH": {"2021": 1650}, "MORAY": {"2021": 1200}})
    councils = ["CITY_OF_EDINBURGH", "MORAY", "CITY_OF_EDINBURGH"]
    old = homes(2021, councils, "D", [1650.00, 1200.00, 825.00], reverse)
    # Full bills follow the published charges, and half a bill stays half.
    for edinburgh, moray in (
        (1378.75, 1362.56),
        (1447.69, 1430.69),
        (1447.69, 1430.69),
        (1563.51, 1573.76),
        (1626.05, 1731.14),
    ):
        old = step(old, p)
        assert old.household.council_tax.tolist() == pytest.approx(
            [edinburgh, moray, edinburgh / 2], abs=0.001
        )


@pytest.mark.parametrize("reverse", [False, True])
def test_named_charge_after_the_last_publication(reverse):
    p = named_charges(
        {
            "SOUTH_AYRSHIRE": {"2027": 5274.30},
            "NORTH_LANARKSHIRE": {"2027-01-01.2028-12-31": 0.01},
            "SCOTTISH_BORDERS": {"2027-01-01.2100-12-31": 771.665},
        }
    )
    councils = [
        "SOUTH_AYRSHIRE",
        "NORTH_LANARKSHIRE",
        "SCOTTISH_BORDERS",
        "SOUTH_AYRSHIRE",
        "GLASGOW_CITY",
    ]
    old = homes(2026, councils, "D", [1694.96, 1554.56, 1618.52, 847.48, 1706], reverse)
    # South Ayrshire returns to 1694.96 * 1.0386 / 1.0013 * 1.0386 / 1.0017,
    # to the penny. Glasgow isn't named and keeps national growth.
    for expected in (
        [5274.3000, 0.0100, 771.6650, 2637.1500, 1769.5512],
        [1822.8600, 0.0100, 771.6650, 911.4300, 1834.7368],
    ):
        old = step(old, p)
        assert old.household.council_tax.tolist() == pytest.approx(expected, abs=0.001)
        reports = [v / 2 for v in expected] + [0.0000] * 5
        if reverse:
            reports.reverse()
        assert old.person.council_tax_benefit_reported.tolist() == pytest.approx(
            reports, abs=0.001
        )
    old = step(old, p)
    forecast = p.gov.local_authorities.council_tax.band_d.amounts.NORTH_LANARKSHIRE
    assert old.household.council_tax.iloc[1] == pytest.approx(
        forecast("2029"), abs=0.001
    )
    assert old.household.council_tax.iloc[2] == pytest.approx(771.6650, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_move_in_a_forecast_year(reverse):
    # LGFA 1992 s 78: the new council's charge. Forecasts to the penny:
    # 1573.70, 1598.65 and 1633.99 in 2026 times 1.0386 / 1.0013 in 2027,
    # then the bill grows by 1.0386 / 1.0017 in 2028.
    councils = ["FIFE", "ANGUS", "HIGHLAND", "FIFE"]
    charges = {k: {"2028": 1000} for k in councils}
    bills = [1731.14, 1731.14, 1731.14, 865.57]
    for p, expected in (
        (named_charges(charges), [1000.0000] * 3 + [500.0000]),
        (parameters, [1692.4504, 1719.2837, 1757.2942, 846.2252]),
    ):
        old = homes(2026, "MORAY", "D", bills, reverse)
        old = step(old, p, local_authority=councils)
        assert old.household.council_tax.tolist() == pytest.approx(
            [1632.3200, 1658.2000, 1694.8600, 816.1600], abs=0.001
        )
        old = step(old, p)
        assert old.household.council_tax.tolist() == pytest.approx(expected, abs=0.001)
        reports = [v / 2 for v in expected] + [0.0000] * 4
        if reverse:
            reports.reverse()
        assert old.person.council_tax_benefit_reported.tolist() == pytest.approx(
            reports, abs=0.001
        )


def test_two_moves_into_a_named_charge():
    p = named_charges({"FIFE": {"2029": 1000}})
    old = homes(2026, "MORAY", "D", [1731.14])
    old = step(old, p, local_authority="ANGUS", council_tax_band="H")
    # Band H is 882 / 360 of band D.
    assert old.household.council_tax.iloc[0] == pytest.approx(4062.5900, abs=0.001)
    old = step(old, p, local_authority="FIFE", council_tax_band="D")
    assert old.household.council_tax.iloc[0] == pytest.approx(1692.4500, abs=0.001)
    old = step(old, p)
    assert old.household.council_tax.iloc[0] == pytest.approx(1000.0000, abs=0.001)


def test_arrival_from_wales_in_a_forecast_year():
    old = homes(2026, "CARDIFF", "D", [2013.18])
    old.household["region"] = "WALES"
    new = step(old, parameters, region="SCOTLAND", local_authority="FIFE")
    assert new.household.council_tax.iloc[0] == pytest.approx(1632.3200, abs=0.001)


def test_zero_then_a_named_charge():
    p = named_charges({"GLASGOW_CITY": {"2026": 0, "2027": 1000}})
    old = homes(2025, "GLASGOW_CITY", "D", [1611.00])
    # 1834.74 is 1706 * 1.0386 / 1.0013 * 1.0386 / 1.0017 to the penny.
    for expected in (0.0000, 1000.0000, 1834.7400):
        old = step(old, p)
        assert old.household.council_tax.iloc[0] == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("stop", ["2027-12-31", "2028-12-31"])
def test_charge_and_proportion_changed_in_a_built_tree(stop, reverse):
    p = parameters.clone()
    tax = p.gov.local_authorities.council_tax
    dates = {"start": instant("2027-01-01"), "stop": instant(stop)}
    tax.band_d.amounts.ABERDEEN_CITY.update(**dates, value=0.01)
    tax.band_d.amounts.ANGUS.update(**dates, value=829.10)
    tax.band_ratios.scotland.D.update(**dates, value=3)
    councils = ["ABERDEEN_CITY", "ANGUS", "ANGUS", "GLASGOW_CITY"]
    old = homes(2026, councils, "D", [1747.54, 1598.65, 799.325, 1706], reverse)
    # LGFA 1992 ss 74 and 78: the year's charge times the year's proportion.
    # Glasgow's charge isn't named: 1706 * 1.0386 / 1.0013 * 3, and then
    # 1.0386 / 1.0017 more. The other two return to the forecast charge.
    after = {
        "2027-12-31": [1879.4100, 1719.2900, 859.6450, 1834.7368],
        "2028-12-31": [0.0300, 2487.3000, 1243.6500, 5504.2105],
    }
    for expected in ([0.0300, 2487.3000, 1243.6500, 5308.6535], after[stop]):
        old = step(old, p)
        assert old.household.council_tax.tolist() == pytest.approx(expected, abs=0.001)
        reports = [v / 2 for v in expected] + [0.0000] * 4
        if reverse:
            reports.reverse()
        assert old.person.council_tax_benefit_reported.tolist() == pytest.approx(
            reports, abs=0.001
        )


@pytest.mark.parametrize("reverse", [False, True])
def test_direct_charge_beside_an_earlier_dated_reform(reverse):
    p = named_charges({"ABERDEEN_CITY": {"2024": 1200}, "ANGUS": {"2024": 1200}})
    tax = p.gov.local_authorities.council_tax
    dates = {"start": instant("2027-01-01"), "stop": instant("2027-12-31")}
    tax.band_d.amounts.ABERDEEN_CITY.update(**dates, value=0.01)
    tax.band_d.amounts.ANGUS.update(**dates, value=829.10)
    tax.band_ratios.scotland.D.update(**dates, value=3)
    councils = ["ABERDEEN_CITY", "ANGUS"]
    old = homes(2026, councils, "D", [1747.54, 1598.65], reverse)
    # 0.01 * 3 and 829.10 * 3, then the forecast charges: 1747.54 and
    # 1598.65 times 1.0386 / 1.0013 and 1.0386 / 1.0017, to the penny.
    for expected in ([0.0300, 2487.3000], [1879.4100, 1719.2900]):
        old = step(old, p)
        assert old.household.council_tax.tolist() == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("dated", [False, True])
@pytest.mark.parametrize("charge", [0.01, 1200, 4819.32])
def test_named_charge_that_the_bill_never_followed(dated, charge):
    """No charge is known for 2020, so the bill keeps national growth in 2021."""
    if dated:
        p = named_charges({"EAST_AYRSHIRE": {"2021": charge}})
    else:
        p = parameters.clone()
        p.gov.local_authorities.council_tax.band_d.amounts.EAST_AYRSHIRE.update(
            start=instant("2021-01-01"), stop=instant("2021-12-31"), value=charge
        )
    old = homes(2020, "EAST_AYRSHIRE", "D", [1606.44])
    for bill in (1702.80, 1792.62, 1882.25, 1882.25, 2032.83, 2173.09):
        old = step(old, p)
        assert old.household.council_tax.iloc[0] == pytest.approx(bill, abs=0.005)


def test_named_charges_from_the_first_year():
    p = named_charges({"EAST_AYRSHIRE": {"2020": 1606.44, "2021": 0.01}})
    old = homes(2020, "EAST_AYRSHIRE", "D", [1606.44])
    for bill in (0.01, 1416.61, 1487.44, 1487.44, 1606.44, 1717.28):
        old = step(old, p)
        assert old.household.council_tax.iloc[0] == pytest.approx(bill, abs=0.001)


def growth_changed_in_a_built_tree(year):
    p = parameters.clone()
    growth = p.gov.economic_assumptions.yoy_growth.obr.council_tax.scotland
    growth.update(
        start=instant(f"{year}-01-01"), stop=instant(f"{year}-12-31"), value=0.12
    )
    return p


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "year, bill, expected",
    [
        # Dundee's 1729.69 x 1.12 / 1.0013. Moray's own 1731.14 stays there.
        (2027, 1731.14, [1934.7400, 1936.3602]),
        # 1729.69 x 1.0386 / 1.0013 x 1.12 / 1.0017.
        (2028, 1795.63, [2006.0100, 2007.6925]),
    ],
)
def test_move_after_growth_changed_in_a_built_tree(year, bill, expected, reverse):
    p = growth_changed_in_a_built_tree(year)
    old = homes(year - 1, "MORAY", "D", [bill, bill], reverse)
    new = step(old, p, local_authority=["DUNDEE_CITY", "MORAY"])
    assert new.household.council_tax.tolist() == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("charge", [0, 0.01, 1000, 5118])
def test_move_to_an_expired_charge_after_growth_changed(charge):
    p = growth_changed_in_a_built_tree(2027)
    p.gov.local_authorities.council_tax.band_d.amounts.GLASGOW_CITY.update(
        start=instant("2026-01-01"), stop=instant("2026-12-31"), value=charge
    )
    old = homes(2026, "MORAY", "D", [1731.14])
    new = step(old, p, local_authority="GLASGOW_CITY")
    # 1706 x 1.12 / 1.0013, to the penny.
    assert new.household.council_tax.iloc[0] == pytest.approx(1908.2400, abs=0.001)


def test_move_after_receipts_fall_to_nil():
    p = parameters.clone()
    p.gov.economic_assumptions.yoy_growth.obr.council_tax.scotland.update(
        start=instant("2027-01-01"), stop=instant("2027-12-31"), value=-1
    )
    old = homes(2026, "MORAY", "D", [1731.14, 1731.14])
    old = step(old, p, local_authority=["GLASGOW_CITY", "MORAY"])
    assert old.household.council_tax.tolist() == [0, 0]
    assert step(old, p).household.council_tax.tolist() == [0, 0]


CAP_PATH = "gov.contrib.scotland.council_tax_growth_limit"


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("dated", [False, True])
def test_move_under_a_cap(dated, reverse):
    """The cap limits the home's own bill, not also the charge it moves to."""
    if dated:
        p = Simulation(
            reform={
                CAP_PATH + ".in_effect": {"2027": True},
                CAP_PATH + ".maximum_bill_growth": {"2027": 0.02},
            },
            situation={"people": {"p": {"age": {2026: 35}}}},
        ).tax_benefit_system.parameters
    else:
        p = parameters.clone()
        for name, value in (("in_effect", True), ("maximum_bill_growth", 0.02)):
            p.get_child(CAP_PATH + "." + name).update(
                start=instant("2027-01-01"), stop=instant("2027-12-31"), value=value
            )
    old = homes(2026, "MORAY", "D", [1731.14] * 3, reverse)
    new = step(old, p, local_authority=["GLASGOW_CITY", "FIFE", "MORAY"])
    # 1731.14 x 1.02, Fife's own forecast, and 1731.14 x 1.02.
    assert new.household.council_tax.tolist() == pytest.approx(
        [1765.7628, 1632.3200, 1765.7628], abs=0.001
    )


@pytest.mark.parametrize(
    "share, band, part", [(1, "D", 1), (1, "D", 0.75), (2.45, "H", 1)]
)
def test_frozen_bill_that_came_to_the_named_charge(share, band, part):
    """The earlier council is missing, but the bill is a share of the charge."""
    p = parameters.clone()
    p.gov.local_authorities.council_tax.band_d.amounts.FALKIRK.update(
        start=instant("2025-01-01"), stop=instant("2025-12-31"), value=1363.82
    )
    for name, value in (("in_effect", True), ("maximum_bill_growth", 0)):
        p.get_child(CAP_PATH + "." + name).update(
            start=instant("2025-01-01"), stop=instant("2025-12-31"), value=value
        )
    old = homes(2024, [None], band, [1363.82 * share * part])
    for charge in (1363.82, 1715.09):
        old = step(old, p, local_authority="FALKIRK")
        assert old.household.council_tax.iloc[0] == pytest.approx(
            charge * share * part, abs=0.001
        )


@pytest.mark.parametrize(
    "charge, expected",
    [
        (1363.80, 1715.1152),
        (1363.84, 1715.0648),
        (1373.82, 1702.6059),
        (1378.99, 1696.2226),
        (1515.35, 1543.5868),
    ],
)
def test_frozen_bill_close_to_the_named_charge(charge, expected):
    """1363.82 x 1715.09 / charge. National growth would give £1,461.15."""
    p = parameters.clone()
    p.gov.local_authorities.council_tax.band_d.amounts.FALKIRK.update(
        start=instant("2025-01-01"), stop=instant("2025-12-31"), value=charge
    )
    for name, value in (("in_effect", True), ("maximum_bill_growth", 0)):
        p.get_child(CAP_PATH + "." + name).update(
            start=instant("2025-01-01"), stop=instant("2025-12-31"), value=value
        )
    old = homes(2024, [None], "D", [1363.82])
    for bill in (1363.82, expected):
        old = step(old, p, local_authority="FALKIRK")
        assert old.household.council_tax.iloc[0] == pytest.approx(bill, abs=0.001)


@pytest.mark.parametrize("later", [None, 1000])
@pytest.mark.parametrize(
    "growth, charge, first, second",
    [
        # The next charge is due in full: 1706 x 1.0386 / 1.0013, or £1,000.
        (0, 0.01, 1611.0000, 1769.5500),
        (0.02, 5000, 1643.2200, 1769.5500),
    ],
)
def test_limit_keeps_a_bill_off_the_named_charge(growth, charge, first, second, later):
    p = parameters.clone()
    amount = p.gov.local_authorities.council_tax.band_d.amounts.GLASGOW_CITY
    for year, value in ((2026, charge), (2027, later)):
        if value is not None:
            amount.update(
                start=instant(f"{year}-01-01"),
                stop=instant(f"{year}-12-31"),
                value=value,
            )
    for name, value in (("in_effect", True), ("maximum_bill_growth", growth)):
        p.get_child(CAP_PATH + "." + name).update(
            start=instant("2026-01-01"), stop=instant("2026-12-31"), value=value
        )
    old = homes(2025, "GLASGOW_CITY", "D", [1611.00])
    for bill in (first, later or second):
        old = step(old, p)
        assert old.household.council_tax.iloc[0] == pytest.approx(bill, abs=0.001)


@pytest.mark.parametrize("growth", [0, 0.01])
@pytest.mark.parametrize("share", [1, 0.75])
def test_move_after_a_limit_has_ended(growth, share):
    """Fife's forecast is 1573.70 x 1.0386 / 1.0013. Moray's own bill stays lower."""
    p = parameters.clone()
    for name, value in (("in_effect", True), ("maximum_bill_growth", growth)):
        p.get_child(CAP_PATH + "." + name).update(
            start=instant("2026-01-01"), stop=instant("2026-12-31"), value=value
        )
    first = 1573.76 * share * (1 + growth)
    old = step(homes(2025, "MORAY", "D", [1573.76 * share] * 2), p)
    assert old.household.council_tax.tolist() == pytest.approx([first] * 2, abs=0.001)
    new = step(old, p, local_authority=["FIFE", "MORAY"])
    assert new.household.council_tax.tolist() == pytest.approx(
        [1632.32 * share, first * 1.0386 / 1.0013], abs=0.01
    )


def test_named_charge_after_a_capped_one():
    """Moray: £1,750.39 in 2026 beside a cap of 10%, then £1,000."""
    p = named_charges({"MORAY": {"2026": 1750.39, "2027": 1000}})
    for name, value in (("in_effect", True), ("maximum_bill_growth", 0.1)):
        p.get_child(CAP_PATH + "." + name).update(
            start=instant("2026-01-01"), stop=instant("2026-12-31"), value=value
        )
    old = homes(2025, "MORAY", "D", [1573.76, 1180.32])
    for bills in ([1731.1360, 1298.3520], [1000.0000, 750.0000]):
        old = step(old, p)
        assert old.household.council_tax.tolist() == pytest.approx(bills, abs=0.001)


def test_return_to_the_forecast_after_growth_changed_in_a_built_tree():
    p = growth_changed_in_a_built_tree(2028)
    p.gov.local_authorities.council_tax.band_d.amounts.GLASGOW_CITY.update(
        start=instant("2027-01-01"), stop=instant("2027-12-31"), value=1000
    )
    old = homes(2026, "GLASGOW_CITY", "D", [1706.00])
    # 1706 x 1.0386 / 1.0013 x 1.12 / 1.0017, to the penny.
    for bill in (1000.0000, 1978.5300):
        old = step(old, p)
        assert old.household.council_tax.iloc[0] == pytest.approx(bill, abs=0.001)


@pytest.mark.parametrize(
    "council, charges, years",
    [
        ("ABERDEEN_CITY", {"2024": 1200}, [2024]),
        ("GLASGOW_CITY", {"2026": 1000}, [2026]),
        ("FIFE", {"2029": 1000}, [2029]),
        ("CITY_OF_EDINBURGH", {"2021": 1650}, [2021]),
        ("MORAY", {"2019": 1200, "2025": 0}, [2019]),
        ("ANGUS", {"2024-01-01.2027-12-31": 1200}, [2024, 2025, 2026, 2027]),
    ],
)
def test_dated_charge_is_named_in_its_own_years(council, charges, years):
    p = named_charges({council: charges})
    named = [y for y in range(2015, 2032) if _reform_names_charge(p, council, y)]
    assert named == years


@pytest.mark.parametrize("missing", [None, float("nan")])
def test_freeze_and_zero_charge_with_the_earlier_council_missing(missing):
    p = parameters.clone()
    p.gov.local_authorities.council_tax.band_d.amounts.MORAY.update(
        start=instant("2025-01-01"), stop=instant("2025-12-31"), value=0
    )
    limit = p.gov.contrib.scotland.council_tax_growth_limit
    limit.in_effect.update(start=instant("2025-04-01"), value=True)
    limit.maximum_bill_growth.update(start=instant("2025-04-01"), value=0)
    old = homes(2024, missing, "D", [1430.69, 715.345])
    # A freeze holds the bill of the year before.
    for _ in range(2):
        old = step(old, p, local_authority="MORAY")
        assert old.household.council_tax.tolist() == [1430.6900, 715.3450]
        assert old.person.council_tax_benefit_reported.tolist() == [
            715.3450,
            357.6725,
            0.0000,
            0.0000,
        ]


@pytest.mark.parametrize(
    "charges, expected",
    [
        # 1706 * 1.0386 / 1.0013 to the penny, not 1000 grown.
        ({2026: 1000}, [1000.0000, 1769.5500, 1834.7356]),
        ({2026: 0, 2027: 1000}, [0.0000, 1000.0000, 1834.7400]),
    ],
)
def test_charge_changed_in_a_built_tree_ends(charges, expected):
    p = parameters.clone()
    amount = p.gov.local_authorities.council_tax.band_d.amounts.GLASGOW_CITY
    for year, value in charges.items():
        amount.update(
            start=instant(f"{year}-01-01"), stop=instant(f"{year}-12-31"), value=value
        )
    old = homes(2025, "GLASGOW_CITY", "D", [1611.00])
    for bill in expected:
        old = step(old, p)
        assert old.household.council_tax.iloc[0] == pytest.approx(bill, abs=0.001)


@pytest.mark.parametrize("growth", [None, 0.12, -0.05])
def test_no_charge_is_named_without_a_charge_reform(growth):
    p = parameters
    if growth is not None:
        path = "gov.economic_assumptions.yoy_growth.obr.council_tax."
        p = Simulation(
            reform={
                path + nation: {"2027": growth, "2029": growth}
                for nation in ("england", "scotland", "wales")
            },
            situation={"people": {"p": {"age": {2026: 35}}}},
        ).tax_benefit_system.parameters
    names = p.gov.local_authorities.council_tax.band_d.amounts.children
    named = [
        (name, year)
        for name in names
        for year in range(2015, 2032)
        if _reform_names_charge(p, name, year)
    ]
    assert named == []


def test_persistent_zero_and_reversal():
    p = parameters.clone()
    amount = p.gov.local_authorities.council_tax.band_d.amounts.GLASGOW_CITY
    amount.update(start=instant("2026-01-01"), value=0)
    old = homes(2025, "GLASGOW_CITY", "D", [1611.00])
    for year in range(2026, 2029):
        old = step(old, p)
        assert old.household.council_tax.iloc[0] == 0.0000
    amount.update(start=instant("2026-01-01"), value=1706)
    base = homes(2025, "GLASGOW_CITY", "D", [1611.00])
    assert step(base, p).household.council_tax.iloc[0] == pytest.approx(
        1706.0000, abs=0.001
    )


def test_zero_in_observed_year():
    p = parameters.clone()
    amount = p.gov.local_authorities.council_tax.band_d.amounts.GLASGOW_CITY
    amount.update(start=instant("2025-01-01"), stop=instant("2025-12-31"), value=0)
    old = homes(2025, "GLASGOW_CITY", "D", [0.00, 1611.00])
    # A positive observation still describes the original published charge.
    assert step(old, p).household.council_tax.tolist() == pytest.approx(
        [0.0000, 1706.0000], abs=0.001
    )


def test_projection_rebuilt_from_observations(reform):
    old = homes(2025, "GLASGOW_CITY", "D", [1611.00])
    exported = [frame.to_dict("list") for frame in (old.household, old.person)]
    reloaded = SimpleNamespace(
        time_period="2025",
        household=pd.DataFrame(exported[0]),
        person=pd.DataFrame(exported[1]),
    )
    for _ in range(3):
        old = step(old, reform)
        reloaded = step(reloaded, reform)
        pd.testing.assert_frame_equal(
            reloaded.household, old.household, check_exact=True
        )
        pd.testing.assert_frame_equal(reloaded.person, old.person, check_exact=True)


@pytest.mark.parametrize(
    "cap,charge,expected",
    [
        (0, 1100, 1000.0000),
        (0.1, 1099.99, 1099.9900),
        (0.1, 1100, 1100.0000),
        (0.1, 1100.01, 1100.0000),
    ],
)
def test_limit_after_zero(cap, charge, expected):
    p = parameters.clone()
    amount = p.gov.local_authorities.council_tax.band_d.amounts.ABERDEENSHIRE
    for year, value in [(2024, 1000), (2025, 0), (2026, charge)]:
        amount.update(start=instant(str(year)), value=value)
    limit = p.gov.contrib.scotland.council_tax_growth_limit
    limit.in_effect.update(start=instant("2026-04-01"), value=True)
    limit.maximum_bill_growth.update(start=instant("2026-04-01"), value=cap)
    old = homes(2024, "ABERDEENSHIRE", "D", [1000.00])
    # A freeze holds 1000, a 10% cap allows at most 1000 * 1.1.
    old = step(old, p)
    assert old.household.council_tax.iloc[0] == 0.0000
    assert step(old, p).household.council_tax.iloc[0] == pytest.approx(
        expected, abs=0.001
    )


def test_zero_proportion_in_forecast():
    p = parameters.clone()
    share = p.gov.local_authorities.council_tax.band_ratios.scotland.D
    share.update(start=instant("2027-01-01"), stop=instant("2027-12-31"), value=0)
    old = homes(2026, ["GLASGOW_CITY", "CARDIFF"], "D", [1706.00, 2013.18])
    old.household["region"] = ["SCOTLAND", "WALES"]
    control = step(old, parameters)
    old = step(old, p)
    assert old.household.council_tax.iloc[0] == 0.0000
    assert old.household.council_tax.iloc[1] == control.household.council_tax.iloc[1]
    # 1706 * 1.0386 / 1.0013 * 1.0386 / 1.0017.
    assert step(old, p).household.council_tax.iloc[0] == pytest.approx(
        1834.7368, abs=0.001
    )
