"""Land transaction taxes on the dwellings firms buy.

``firm_residential_stamp_duty_land_tax``,
``firm_residential_land_and_buildings_transaction_tax`` and
``firm_residential_land_transaction_tax`` charge a buyer that is not an
individual at the rates households pay on additional dwellings, so a reform to
those rates moves both. Two parts of Stamp Duty Land Tax are read by the firm
variable alone: the company flat rate and the non-resident surcharge. The
household ``corporate_sdlt`` reads HMRC's receipts, not the rates.

These tests hold whether or not the three variables have been added to
``firm_property_transaction_tax``: they compare the firm totals only where no
firm buys a dwelling.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2026
ALWAYS = "2015-01-01.2035-12-31"
SDLT = "firm_residential_stamp_duty_land_tax"
LBTT = "firm_residential_land_and_buildings_transaction_tax"
LTT = "firm_residential_land_transaction_tax"
NEW_TAXES = (SDLT, LBTT, LTT)
NON_RESIDENTIAL_TAXES = (
    "firm_stamp_duty_land_tax",
    "firm_land_and_buildings_transaction_tax",
    "firm_land_transaction_tax",
)
TOTALS = ("firm_tax", "firm_only_tax", "firm_borne_tax")
HOUSEHOLD_TAXES = (
    "stamp_duty_land_tax",
    "corporate_sdlt",
    "land_and_buildings_transaction_tax",
    "land_transaction_tax",
)

RESIDENTIAL = "gov.hmrc.stamp_duty.residential"
# The third band of the higher rates, £250,000 to £925,000: 10% to 11%.
HIGHER_RATES_REFORM = {
    f"{RESIDENTIAL}.purchase.additional.rate[2].rate": {ALWAYS: 0.11}
}
FLAT_RATE_REFORM = {f"{RESIDENTIAL}.purchase.company_flat_rate": {ALWAYS: 0.2}}
SURCHARGE_REFORM = {f"{RESIDENTIAL}.non_resident_surcharge.rate": {ALWAYS: 0.05}}
SUPPLEMENT_REFORM = {
    "gov.revenue_scotland.lbtt.residential.additional_residence_surcharge": {
        ALWAYS: 0.1
    }
}
# The third band of the Welsh higher rates, £250,000 to £400,000: 10% to 11%.
WELSH_HIGHER_RATES_REFORM = {
    "gov.wra.land_transaction_tax.residential.higher_rate[2].rate": {ALWAYS: 0.11}
}
ABOLITION = {"gov.hmrc.stamp_duty.abolish": {ALWAYS: True}}
RECEIPTS_REFORM = {
    "gov.hmrc.stamp_duty.statistics.residential.corporate.revenue": {ALWAYS: 1e9}
}
OBR_REFORM = {
    "gov.economic_assumptions.yoy_growth.obr.stamp_duty_land_tax.residential": {
        ALWAYS: 0.1
    }
}

PEOPLE = {
    "people": {f"p{i}": {"age": {YEAR: 40}} for i in range(3)},
    "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(3)},
}


def households(price):
    """One household per nation, each buying an additional dwelling."""
    return {
        f"h{i}": {
            "members": [f"p{i}"],
            "region": {YEAR: region},
            "additional_residential_property_purchased": {YEAR: price},
            "shareholding": {YEAR: 0.000001},
        }
        for i, region in enumerate(("LONDON", "SCOTLAND", "WALES"))
    }


FIRMS_WITHOUT_DWELLINGS = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 10},
        "firm_non_residential_consideration": {YEAR: 1_000_000},
        "firm_is_non_resident_dwelling_buyer": {YEAR: True},
    },
    "sole_trader": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_taxable_trading_profit": {YEAR: 60_000},
        "firm_residential_consideration": {YEAR: 300_000},
    },
}


def dwelling_buyer(region, **inputs):
    return {
        "firm_region": {YEAR: region},
        **{name: {YEAR: value} for name, value in inputs.items()},
    }


FIRMS_WITH_DWELLINGS = {
    "english": dwelling_buyer(
        "LONDON",
        firm_residential_consideration=1_200_000,
        firm_n_residential_purchases=4,
    ),
    "non_resident": dwelling_buyer(
        "LONDON",
        firm_residential_flat_rate_consideration=1_000_000,
        firm_is_non_resident_dwelling_buyer=True,
    ),
    "scottish": dwelling_buyer("SCOTLAND", firm_residential_consideration=300_000),
    "welsh": dwelling_buyer("WALES", firm_residential_consideration=300_000),
}
# 4 x (6,250 + 8,750 + 5,000); 19% x 1,000,000.
BASELINE_SDLT = [80_000, 190_000, 0, 0]
# 4,600 + 8% x 300,000.
BASELINE_LBTT = [0, 0, 28_600, 0]
# 9,000 + 5,950 + 5,000.
BASELINE_LTT = [0, 0, 0, 19_950]


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def with_dwellings(reform=None):
    return Simulation(
        situation={
            **PEOPLE,
            "households": households(300_000),
            "firms": FIRMS_WITH_DWELLINGS,
        },
        reform=reform,
    )


# With no dwelling purchase supplied


@pytest.fixture(scope="module")
def without_dwellings():
    return Simulation(
        situation={"firms": FIRMS_WITHOUT_DWELLINGS},
        reform={
            **HIGHER_RATES_REFORM,
            **FLAT_RATE_REFORM,
            **SURCHARGE_REFORM,
            **SUPPLEMENT_REFORM,
            **WELSH_HIGHER_RATES_REFORM,
        },
    )


@pytest.mark.parametrize("variable", NEW_TAXES)
def test_taxes_are_zero_without_purchases_and_for_a_sole_trader(
    without_dwellings, variable
):
    for simulation in (without_dwellings, without_dwellings.baseline):
        assert values(simulation, variable).tolist() == [0, 0]


@pytest.mark.parametrize("variable", (*TOTALS, *NON_RESIDENTIAL_TAXES))
def test_reforms_to_dwelling_rates_move_nothing_without_purchases(
    without_dwellings, variable
):
    assert np.array_equal(
        values(without_dwellings, variable),
        values(without_dwellings.baseline, variable),
    )


# With purchases


@pytest.fixture(scope="module")
def higher_rates_reform():
    return with_dwellings(HIGHER_RATES_REFORM)


def test_each_nation_charges_its_own_firms(higher_rates_reform):
    baseline = higher_rates_reform.baseline
    assert values(baseline, SDLT) == pytest.approx(BASELINE_SDLT, abs=0.01)
    assert values(baseline, LBTT) == pytest.approx(BASELINE_LBTT, abs=0.01)
    assert values(baseline, LTT) == pytest.approx(BASELINE_LTT, abs=0.01)
    for variable in NON_RESIDENTIAL_TAXES:
        assert values(baseline, variable).tolist() == [0, 0, 0, 0]


def test_higher_rates_reform_moves_firms_and_households(higher_rates_reform):
    """The buyers differ, so nothing is counted twice. The household series
    of company receipts does not move."""
    baseline = higher_rates_reform.baseline
    # 1% x 50,000 on each of four purchases.
    change = values(higher_rates_reform, SDLT) - values(baseline, SDLT)
    assert change == pytest.approx([2_000, 0, 0, 0], abs=0.01)
    weighted = _weighted_change(
        _firms(higher_rates_reform), _firms(baseline), SDLT, YEAR
    )
    assert weighted == pytest.approx(2_000, abs=0.01)
    household_change = values(higher_rates_reform, "stamp_duty_land_tax") - values(
        baseline, "stamp_duty_land_tax"
    )
    assert household_change == pytest.approx([500, 0, 0], abs=0.01)
    for variable in (LBTT, LTT, "corporate_sdlt"):
        assert np.array_equal(
            values(higher_rates_reform, variable), values(baseline, variable)
        )


@pytest.mark.parametrize(
    "reform, expected",
    [
        # 20% + 2% on the flat-rate house.
        (FLAT_RATE_REFORM, [80_000, 220_000, 0, 0]),
        # 17% + 5%.
        (SURCHARGE_REFORM, [80_000, 220_000, 0, 0]),
    ],
    ids=["flat_rate", "surcharge"],
)
def test_firm_only_levers_move_no_household_tax(reform, expected):
    simulation = with_dwellings(reform)
    assert values(simulation, SDLT) == pytest.approx(expected, abs=0.01)
    for variable in (LBTT, LTT, *HOUSEHOLD_TAXES):
        assert np.array_equal(
            values(simulation, variable), values(simulation.baseline, variable)
        )


@pytest.mark.parametrize(
    "reform, variable, expected, others",
    [
        # 4,600 + 10% x 300,000.
        (SUPPLEMENT_REFORM, LBTT, [0, 0, 34_600, 0], (SDLT, LTT)),
        # 1% x 50,000 more.
        (WELSH_HIGHER_RATES_REFORM, LTT, [0, 0, 0, 20_450], (SDLT, LBTT)),
    ],
    ids=["scotland", "wales"],
)
def test_devolved_reforms_move_one_nation(reform, variable, expected, others):
    simulation = with_dwellings(reform)
    assert values(simulation, variable) == pytest.approx(expected, abs=0.01)
    for other in others:
        assert np.array_equal(
            values(simulation, other), values(simulation.baseline, other)
        )


def test_abolition_zeroes_the_firm_tax_and_the_household_receipts():
    simulation = with_dwellings(ABOLITION)
    assert values(simulation, SDLT).tolist() == [0, 0, 0, 0]
    assert values(simulation, "corporate_sdlt").tolist() == [0, 0, 0]
    assert values(simulation, LBTT) == pytest.approx(BASELINE_LBTT, abs=0.01)
    assert values(simulation, LTT) == pytest.approx(BASELINE_LTT, abs=0.01)


@pytest.mark.parametrize(
    "reform", [RECEIPTS_REFORM, OBR_REFORM], ids=["receipts", "obr_forecast"]
)
def test_receipts_levers_move_corporate_sdlt_and_not_the_firm_rules(reform):
    simulation = with_dwellings(reform)
    assert np.all(
        values(simulation, "corporate_sdlt")
        != values(simulation.baseline, "corporate_sdlt")
    )
    for variable in NEW_TAXES:
        assert np.array_equal(
            values(simulation, variable), values(simulation.baseline, variable)
        )


# The shared tables


SHARED_RATES_YEARS = (2016, 2017, 2018, 2020, 2021, 2022, 2023, 2024, 2025, 2027)
PRICES = (40_000, 180_000, 300_000, 700_000, 1_000_000, 2_000_000)


@pytest.mark.parametrize(
    "region, pairs",
    [
        ("LONDON", [(SDLT, "stamp_duty_land_tax", 2016)]),
        ("SCOTLAND", [(LBTT, "land_and_buildings_transaction_tax", 2016)]),
        (
            "WALES",
            [(SDLT, "stamp_duty_land_tax", 2016), (LTT, "land_transaction_tax", 2018)],
        ),
    ],
)
def test_a_firm_pays_what_a_household_pays_on_an_additional_dwelling(region, pairs):
    """From £40,000 a company pays the same tables as a household buying an
    additional dwelling, through every change in the bands."""
    ids = range(len(PRICES))
    by_year = {i: dict.fromkeys(SHARED_RATES_YEARS, PRICES[i]) for i in ids}
    regions = dict.fromkeys(SHARED_RATES_YEARS, region)
    simulation = Simulation(
        situation={
            "people": {f"p{i}": {"age": {YEAR: 40}} for i in ids},
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in ids},
            "households": {
                f"h{i}": {
                    "members": [f"p{i}"],
                    "region": regions,
                    "additional_residential_property_purchased": by_year[i],
                }
                for i in ids
            },
            "firms": {
                f"f{i}": {
                    "firm_region": regions,
                    "firm_residential_consideration": by_year[i],
                }
                for i in ids
            },
        }
    )
    for year in SHARED_RATES_YEARS:
        charged = 0
        for firm_tax, household_tax, start in pairs:
            firm = values(simulation, firm_tax, year)
            if year >= start:
                assert firm == pytest.approx(
                    values(simulation, household_tax, year), abs=0.01
                ), (firm_tax, year)
            charged = charged + (firm > 0)
        # Exactly one of the taxes charges every purchase.
        assert np.all(charged == 1), year


def test_averaging_lowers_the_tax_above_the_minimum_and_can_raise_it_across_it():
    """The consideration is split equally between the purchases. That lowers
    the tax where they fall in different bands. It raises the tax where some
    are below £40,000, which alone pay nothing, and gives 0 where the average
    is below it."""

    def buyer(consideration, n=1):
        return dwelling_buyer(
            "LONDON",
            firm_residential_consideration=consideration,
            firm_n_residential_purchases=n,
        )

    simulation = Simulation(
        situation={
            "firms": {
                "small": buyer(100_000),
                "large": buyer(900_000),
                "both": buyer(1_000_000, 2),
                "below": buyer(30_000),
                "above": buyer(60_000),
                "across": buyer(90_000, 2),
                "tiny": buyer(10_000),
                "ordinary": buyer(69_000),
                "average_below": buyer(79_000, 2),
            }
        }
    )
    # 5,000 + 80,000 = 85,000 against 2 x 40,000. 0 + 3,000 against
    # 2 x 5% x 45,000 = 4,500. 0 + 3,450 against 0 on an average of 39,500.
    assert values(simulation, SDLT) == pytest.approx(
        [5_000, 80_000, 80_000, 0, 3_000, 4_500, 0, 3_450, 0], abs=0.01
    )
