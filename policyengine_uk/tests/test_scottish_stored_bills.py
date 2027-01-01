from types import SimpleNamespace

import pandas as pd
import pytest
from policyengine_core.periods import instant

from policyengine_uk import parameters
from policyengine_uk.data.economic_assumptions import uprate_council_tax


def test_aberdeenshire_stored_bill():
    # Scottish Government Band D rates, 2025-26 and 2026-27.
    previous = SimpleNamespace(
        household=pd.DataFrame({"council_tax": [1532.76]}),
        person=pd.DataFrame({"person_household_id": [1, 1]}),
    )
    current = SimpleNamespace(
        time_period="2026",
        household=pd.DataFrame(
            {
                "household_id": [1],
                "region": ["SCOTLAND"],
                "local_authority": ["ABERDEENSHIRE"],
                "council_tax_band": ["D"],
            }
        ),
        person=previous.person.copy(),
    )
    uprate_council_tax(current, previous, parameters)
    assert current.household.council_tax.iloc[0] == pytest.approx(1686.04, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_local_growth_preserves_shares_and_person_order(reverse):
    # Half of Aberdeenshire Band D and a full Aberdeen City bill.
    people = pd.DataFrame(
        {
            "person_household_id": [2, 1, 1],
            "council_tax_benefit_reported": [818.135, 383.19, 0],
        }
    )
    expected = [873.77, 421.51, 0]
    if reverse:
        people = people.iloc[::-1]
        expected.reverse()
    previous = SimpleNamespace(
        household=pd.DataFrame({"council_tax": [766.38, 1636.27]}), person=people
    )
    current = SimpleNamespace(
        time_period="2026",
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "region": "SCOTLAND",
                "local_authority": ["ABERDEENSHIRE", "ABERDEEN_CITY"],
            }
        ),
        person=people.copy(),
    )
    uprate_council_tax(current, previous, parameters)
    assert current.household.council_tax.tolist() == pytest.approx(
        [843.02, 1747.54], abs=0.001
    )
    assert current.person.council_tax_benefit_reported.tolist() == pytest.approx(
        expected, abs=0.001
    )


def projected_bill(year, council, p=parameters, region="SCOTLAND"):
    previous = SimpleNamespace(
        household=pd.DataFrame({"council_tax": [1000.0]}), person=pd.DataFrame()
    )
    current = SimpleNamespace(
        time_period=str(year),
        household=pd.DataFrame({"region": [region], "local_authority": [council]}),
        person=pd.DataFrame(),
    )
    uprate_council_tax(current, previous, p)
    return current.household.council_tax.iloc[0]


@pytest.mark.parametrize("year", [2015, 2025, 2027, 2030])
def test_synthetic_charges_do_not_supply_local_growth(year):
    if year == 2025:
        # Both charges are published: £1,000 × 1,532.76 / 1,393.42.
        assert projected_bill(year, "ABERDEENSHIRE") == pytest.approx(
            1099.9986, abs=0.001
        )
        return
    assert projected_bill(year, "ABERDEENSHIRE") == projected_bill(year, None)


@pytest.mark.parametrize("council", [None, "UNKNOWN", "MAIDSTONE"])
def test_missing_or_default_council_keeps_national_growth(council):
    # 2026 Scottish receipts growth, divided by household weight growth.
    assert projected_bill(2026, council) == pytest.approx(
        1000 * 1.073509 / 1.002, abs=0.001
    )


def test_scottish_council_does_not_override_another_region():
    assert projected_bill(2026, "ABERDEENSHIRE", region="WALES") == projected_bill(
        2026, None, region="WALES"
    )


@pytest.mark.parametrize(
    "cap,charge,expected",
    [(0, 1100, 1000), (0.1, 1099.99, 1099.99), (0.1, 1100, 1100), (0.1, 1100.01, 1100)],
)
def test_limit_applies_to_local_growth(cap, charge, expected):
    p = parameters.clone()
    limit = p.gov.contrib.scotland.council_tax_growth_limit
    limit.in_effect.update(start=instant("2026-04-01"), value=True)
    limit.maximum_bill_growth.update(start=instant("2026-04-01"), value=cap)
    amount = p.gov.local_authorities.council_tax.band_d.amounts.ABERDEENSHIRE
    amount.update(start=instant("2025-01-01"), value=1000)
    amount.update(start=instant("2026-01-01"), value=charge)
    assert projected_bill(2026, "ABERDEENSHIRE", p) == pytest.approx(
        expected, abs=0.005
    )


def project(households, year, destinations=None):
    previous = SimpleNamespace(household=households, person=pd.DataFrame())
    current = SimpleNamespace(
        household=households.copy(), time_period=str(year), person=pd.DataFrame()
    )
    if destinations is not None:
        current.household["local_authority"] = destinations
        current.household["region"] = "SCOTLAND"
    uprate_council_tax(current, previous, parameters)
    return current.household


def test_all_scottish_bills_from_2024():
    # Scottish Government Band D rates by year, excluding water charges.
    rates = [
        ("ABERDEEN_CITY", 1489.55, 1636.2700, 1747.5400),
        ("ABERDEENSHIRE", 1393.42, 1532.7600, 1686.0400),
        ("ANGUS", 1316.68, 1461.5200, 1598.6500),
        ("ARGYLL_AND_BUTE", 1479.20, 1625.6400, 1783.3300),
        ("CITY_OF_EDINBURGH", 1447.69, 1563.5100, 1626.0500),
        ("CLACKMANNANSHIRE", 1410.96, 1594.3800, 1683.6700),
        ("DUMFRIES_AND_GALLOWAY", 1334.85, 1454.9800, 1578.6500),
        ("DUNDEE_CITY", 1486.43, 1605.3400, 1729.6900),
        ("EAST_AYRSHIRE", 1487.44, 1606.4400, 1717.2800),
        ("EAST_DUNBARTONSHIRE", 1415.66, 1599.7000, 1751.6700),
        ("EAST_LOTHIAN", 1435.62, 1579.1800, 1697.6200),
        ("EAST_RENFREWSHIRE", 1415.22, 1528.4400, 1620.1500),
        ("FALKIRK", 1363.82, 1576.7700, 1715.0900),
        ("FIFE", 1385.18, 1498.7600, 1573.7000),
        ("GLASGOW_CITY", 1499.00, 1611.0000, 1706.0000),
        ("HIGHLAND", 1427.19, 1527.0900, 1633.9900),
        ("INVERCLYDE", 1547.01, 1551.3000, 1673.8500),
        ("MIDLOTHIAN", 1514.73, 1666.2000, 1816.1600),
        ("MORAY", 1430.69, 1573.7600, 1731.1400),
        ("NA_H_EILEANAN_SIAR", 1290.75, 1387.5600, 1505.5000),
        ("NORTH_AYRSHIRE", 1452.12, 1553.7700, 1685.8400),
        ("NORTH_LANARKSHIRE", 1320.78, 1452.8600, 1554.5600),
        ("ORKNEY_ISLANDS", 1369.21, 1574.6000, 1669.0700),
        ("PERTH_AND_KINROSS", 1403.69, 1537.0400, 1673.8400),
        ("RENFREWSHIRE", 1436.17, 1572.6100, 1690.5600),
        ("SCOTTISH_BORDERS", 1356.11, 1491.7200, 1618.5200),
        ("SHETLAND_ISLANDS", 1260.61, 1386.6700, 1487.9000),
        ("SOUTH_AYRSHIRE", 1453.16, 1569.4100, 1694.9600),
        ("SOUTH_LANARKSHIRE", 1300.81, 1378.8500, 1468.4700),
        ("STIRLING", 1481.50, 1611.7800, 1752.8700),
        ("WEST_DUNBARTONSHIRE", 1398.98, 1559.8600, 1681.5300),
        ("WEST_LOTHIAN", 1390.96, 1515.4500, 1627.5900),
    ]
    names, bills, first, second = zip(*rates)
    homes = pd.DataFrame(
        {"region": "SCOTLAND", "local_authority": names, "council_tax": bills}
    )
    homes = project(homes, 2025)
    assert homes.council_tax.tolist() == pytest.approx(first, abs=0.001)
    assert project(homes, 2026).council_tax.tolist() == pytest.approx(second, abs=0.001)


def test_highland_from_2022():
    homes = pd.DataFrame(
        {"region": "SCOTLAND", "local_authority": "HIGHLAND", "council_tax": [1372.29]}
    )
    for year, charge in enumerate([1427.1800, 1427.1900, 1527.0900, 1633.9900], 2023):
        homes = project(homes, year)
        assert homes.council_tax.iloc[0] == pytest.approx(charge, abs=0.001)


def test_discount_from_rounded_bill():
    homes = pd.DataFrame(
        {
            "region": "SCOTLAND",
            "local_authority": "NA_H_EILEANAN_SIAR",
            "council_tax": [968.06],
        }
    )
    # Each published charge times 968.06 / 1290.75.
    for year, expected in enumerate([1040.6673, 1129.1221], 2025):
        homes = project(homes, year)
        assert homes.council_tax.iloc[0] == pytest.approx(expected, abs=0.001)


def test_previous_council_on_move():
    city, shire = "ABERDEEN_CITY", "ABERDEENSHIRE"
    homes = pd.DataFrame(
        {
            "region": ["SCOTLAND", "SCOTLAND", "SOUTH_EAST", "SCOTLAND", "SCOTLAND"],
            "local_authority": [city, shire, "MAIDSTONE", None, "MAIDSTONE"],
            "council_tax": [1636.27, 1532.76, 2403.78, 1000.0, 1000.0],
        }
    )
    moved = project(homes, 2026, [shire, city, shire, shire, shire])
    national = 1000 * 1.073509 / 1.002
    assert moved.council_tax.tolist() == pytest.approx(
        [1686.0400, 1747.5400, 1686.0400, national, national], abs=0.001
    )


def test_band_and_border_on_move():
    # LGFA 1992 ss. 5 and 74: band H is 18/9 of band D in Wales and 882/360 in
    # Scotland, and band A 240/360. Last: no council entered before the move.
    shire = "ABERDEENSHIRE"
    homes = pd.DataFrame(
        {
            "region": ["WALES", "SCOTLAND", "SCOTLAND", "SCOTLAND", "SCOTLAND"],
            "local_authority": ["CARDIFF", "SOUTH_LANARKSHIRE", shire, shire, shire],
            "council_tax_band": ["H", "H", "H", "H", None],
            "council_tax": [3852.36, 2533.64, 3755.26, 3755.26, 1532.76],
        }
    )
    current = homes.copy()
    current["region"] = "SCOTLAND"
    current["local_authority"] = [shire, "STIRLING", shire, shire, shire]
    current["council_tax_band"] = ["H", "A", "D", "H", "D"]

    def bills(before, after):
        now = SimpleNamespace(
            household=after.copy(), time_period="2026", person=pd.DataFrame()
        )
        before = SimpleNamespace(household=before, person=pd.DataFrame())
        uprate_council_tax(now, before, parameters)
        return now.household.council_tax.tolist()

    assert bills(homes, current) == pytest.approx(
        [4130.7980, 876.4361, 1686.0391, 4130.7958, 1686.0400], abs=0.001
    )
    english = homes.iloc[:1].drop(columns="local_authority")
    english = english.assign(
        region="SOUTH_EAST", council_tax_band="D", council_tax=2403.78
    )
    arrived = current.iloc[:1].assign(council_tax_band="D")
    assert bills(english, arrived) == pytest.approx(
        [2403.78 * 1.073509 / 1.002], abs=0.001
    )


def moved_bill(before, after, p=parameters):
    """The bill for 2026-27 of a home with these entries for 2025-26."""
    now = SimpleNamespace(
        household=pd.DataFrame([{"region": "SCOTLAND", **after}]),
        time_period="2026",
        person=pd.DataFrame(),
    )
    then = SimpleNamespace(household=pd.DataFrame([before]), person=pd.DataFrame())
    uprate_council_tax(now, then, p)
    return now.household.council_tax.iloc[0]


@pytest.mark.parametrize(
    "old, council, cap, expected",
    [
        # The parameter holds the bill flat, or lets it grow by a tenth, at most.
        (("WALES", "CARDIFF", "H", 3852.36), "ABERDEENSHIRE", 0, 3852.3600),
        (("SOUTH_EAST", "MAIDSTONE", "A", 1602.52), "ABERDEENSHIRE", 0, 1602.5200),
        (("SCOTLAND", "FIFE", "A", 999.17), "CITY_OF_EDINBURGH", 0.1, 1099.0870),
        # A limit far above the growth: £3,755.26 x £1,686.04 / £1,532.76.
        (("SCOTLAND", "ABERDEENSHIRE", "H", 3755.26), "ABERDEENSHIRE", 9, 4130.7958),
    ],
)
def test_limit_holds_the_bill_after_a_move(old, council, cap, expected):
    p = parameters.clone()
    limit = p.gov.contrib.scotland.council_tax_growth_limit
    limit.in_effect.update(start=instant("2026-04-01"), value=True)
    limit.maximum_bill_growth.update(start=instant("2026-04-01"), value=cap)
    names = ["region", "local_authority", "council_tax_band", "council_tax"]
    after = {"local_authority": council, "council_tax_band": "H"}
    bill = moved_bill(dict(zip(names, old)), after, p)
    assert bill == pytest.approx(expected, abs=0.001)


def test_earlier_council_tells_the_nation():
    # Cardiff band H is 18/9 of band D. No earlier region is entered.
    before = {
        "local_authority": "CARDIFF",
        "council_tax_band": "H",
        "council_tax": 3852.36,
    }
    after = {"local_authority": "ABERDEENSHIRE", "council_tax_band": "H"}
    assert moved_bill(before, after) == pytest.approx(4130.7980, abs=0.001)


@pytest.mark.parametrize(
    "old, new, expected",
    [
        # SI 1992/1335 reg 4: the band below. Edinburgh's bands D and C.
        (("FIFE", "D", True, 1332.23), ("CITY_OF_EDINBURGH", "E", True), 1626.0486),
        (("FIFE", "E", True, 1498.76), ("CITY_OF_EDINBURGH", "D", True), 1445.3778),
        # It starts: band C, and five ninths of band D in band A.
        (
            ("ABERDEENSHIRE", "D", False, 1532.76),
            ("ABERDEENSHIRE", "D", True),
            1498.7022,
        ),
        (
            ("ABERDEENSHIRE", "A", False, 1021.84),
            ("ABERDEENSHIRE", "A", True),
            936.6889,
        ),
        # It stays, and it ends.
        (
            ("ABERDEENSHIRE", "D", True, 1362.45),
            ("ABERDEENSHIRE", "D", True),
            1498.6986,
        ),
        (
            ("ABERDEENSHIRE", "D", True, 1362.45),
            ("ABERDEENSHIRE", "D", False),
            1686.0360,
        ),
        # It stays too if the later year doesn't mention it.
        (("ABERDEENSHIRE", "D", True, 1362.45), ("ABERDEENSHIRE", "D"), 1498.6986),
    ],
)
def test_disabled_band_reduction(old, new, expected):
    flag = "has_council_tax_disabled_band_reduction"
    names = ["local_authority", "council_tax_band", flag, "council_tax"]
    before = {"region": "SCOTLAND", **dict(zip(names, old))}
    bill = moved_bill(before, dict(zip(names, new)))
    assert bill == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("bill, expected", [(0, 0), (1021.84, 1124.0267)])
def test_band_without_a_charge_for_one_year(bill, expected):
    p = parameters.clone()
    share = p.gov.local_authorities.council_tax.band_ratios.scotland.A
    share.update(start=instant("2025-01-01"), stop=instant("2025-12-31"), value=0)
    before = {
        "region": "SCOTLAND",
        "local_authority": "ABERDEENSHIRE",
        "council_tax_band": "A",
        "council_tax": bill,
    }
    after = {"local_authority": "ABERDEENSHIRE", "council_tax_band": "A"}
    # Nothing to compare with, so only the charge: x £1,686.04 / £1,532.76.
    assert moved_bill(before, after, p) == pytest.approx(expected, abs=0.001)


def test_scottish_history_preserves_earlier_proxy():
    amount = parameters.gov.local_authorities.council_tax.band_d.amounts.MORAY
    assert amount("2021") == 1573.7600
    assert amount("2022") == 1362.5600
    assert projected_bill(2022, "MORAY") == projected_bill(2022, None)


def test_scottish_growth_reform_only_moves_unpublished_steps():
    p = parameters.clone()
    growth = p.gov.economic_assumptions.yoy_growth.obr.council_tax.scotland
    growth.update(start=instant("2025-01-01"), value=0.0)
    assert projected_bill(2025, "ABERDEENSHIRE", p) == pytest.approx(
        1099.9986, abs=0.001
    )
    assert projected_bill(2025, None, p) != projected_bill(2025, None)
    assert projected_bill(2027, "ABERDEENSHIRE", p) == projected_bill(2027, None, p)
    assert projected_bill(2027, None, p) != projected_bill(2027, None)
