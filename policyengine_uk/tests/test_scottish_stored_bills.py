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
    assert current.household.council_tax.iloc[0] == pytest.approx(1686.04, abs=0.01)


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
        [843.02, 1747.54], abs=0.01
    )
    assert current.person.council_tax_benefit_reported.tolist() == pytest.approx(
        expected, abs=0.01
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
    assert projected_bill(year, "ABERDEENSHIRE") == projected_bill(year, None)


@pytest.mark.parametrize("council", [None, "UNKNOWN", "MAIDSTONE"])
def test_missing_or_default_council_keeps_national_growth(council):
    # 2026 Scottish receipts growth, divided by household weight growth.
    assert projected_bill(2026, council) == pytest.approx(
        1000 * 1.073509 / 1.002, abs=0.01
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
