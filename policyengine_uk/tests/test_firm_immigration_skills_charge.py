"""Gate for the immigration skills charge, paid by the sponsor.

firm_immigration_skills_charge is certificates times the first-12-months
amount plus further 6-month periods times the each-further-6-months amount,
at the small or charitable amounts or the other amounts (Immigration Skills
Charge Regulations 2017 reg. 3 and Schedule). Its two count inputs default to
0, so with them unset the charge is 0 and nothing else may move, even under a
reform to every amount.

These tests hold whether or not firm_immigration_skills_charge has been added
to firm_tax and firm_only_tax: they compare the totals only where no firm
supplies a certificate.
"""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
RATE = "gov.home_office.immigration_skills_charge.rate"
LEAVES = (
    "small_or_charitable_first_twelve_months",
    "small_or_charitable_each_further_six_months",
    "other_first_twelve_months",
    "other_each_further_six_months",
)
# The four amounts from 2020 to 2035, under the reform: £2,000 a certificate
# and £1,000 a further period for every sponsor.
REFORM = {
    f"{RATE}.{leaf}": {ALWAYS: 2_000 if "first" in leaf else 1_000} for leaf in LEAVES
}
TOTALS = ("firm_tax", "firm_only_tax")
CHARGE = "firm_immigration_skills_charge"

# The Schedule to SI 2017/499, both columns (small or charitable, other), by
# the upper end of each period of prospective employment in months, as made
# (from 6 April 2017) and as substituted by SI 2025/1324 (from 16 December
# 2025), read on legislation.gov.uk.
SCHEDULE = {
    "2017-04-06": {
        12: (364, 1_000),
        18: (546, 1_500),
        24: (728, 2_000),
        30: (910, 2_500),
        36: (1_092, 3_000),
        42: (1_274, 3_500),
        48: (1_456, 4_000),
        54: (1_638, 4_500),
        60: (1_820, 5_000),
    },
    "2025-12-16": {
        12: (480, 1_320),
        18: (720, 1_980),
        24: (960, 2_640),
        30: (1_200, 3_300),
        36: (1_440, 3_960),
        42: (1_680, 4_620),
        48: (1_920, 5_280),
        54: (2_160, 5_940),
        60: (2_400, 6_600),
    },
}

FIRMS_WITHOUT_CERTIFICATES = {
    "company": {
        "firm_taxable_trading_profit": {YEAR: 1_000_000},
        "firm_paybill": {YEAR: 400_000},
        "firm_employees": {YEAR: 300},
        "firm_standard_rated_supplies": {YEAR: 2_000_000},
    },
    "charity": {
        "firm_is_charity": {YEAR: True},
        "firm_paybill": {YEAR: 100_000},
        "firm_employees": {YEAR: 5},
    },
}
# Large sponsor, small sponsor, a sponsor with no headcount, negative inputs.
SPONSORS = {
    "large": {"firm_employees": 300, "certificates": 14, "periods": 40},
    "small": {"firm_employees": 20, "certificates": 4, "periods": 27},
    "no_headcount": {"certificates": 10, "periods": 40},
    "negative": {"firm_employees": 300, "certificates": -5, "periods": -4},
}
YEARS = (2016, 2017, 2024, 2025, 2026, 2027)


def sponsor(inputs):
    firm = {
        "firm_skills_charge_certificates": {
            year: inputs["certificates"] for year in YEARS
        },
        "firm_skills_charge_further_six_month_periods": {
            year: inputs["periods"] for year in YEARS
        },
    }
    if "firm_employees" in inputs:
        firm["firm_employees"] = {year: inputs["firm_employees"] for year in YEARS}
    return firm


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


# Parameters


@pytest.fixture(scope="module")
def rate():
    return CountryTaxBenefitSystem().parameters.get_child(RATE)


@pytest.mark.parametrize("date", sorted(SCHEDULE))
def test_the_four_amounts_rebuild_every_row_of_the_schedule(rate, date):
    small_first = rate.small_or_charitable_first_twelve_months(date)
    small_further = rate.small_or_charitable_each_further_six_months(date)
    other_first = rate.other_first_twelve_months(date)
    other_further = rate.other_each_further_six_months(date)
    for months, printed in SCHEDULE[date].items():
        further_periods = (months - 12) // 6
        rebuilt = (
            small_first + further_periods * small_further,
            other_first + further_periods * other_further,
        )
        assert rebuilt == printed, months


def test_the_amounts_are_zero_before_the_charge_started(rate):
    for leaf in LEAVES:
        assert rate.get_child(leaf)("2017-04-05") == 0, leaf


# With the inputs unset


@pytest.fixture(scope="module")
def unset():
    return Simulation(situation={"firms": FIRMS_WITHOUT_CERTIFICATES}, reform=REFORM)


def test_charge_is_zero_with_the_inputs_unset(unset):
    assert values(unset.baseline, CHARGE).tolist() == [0, 0]
    assert values(unset, CHARGE).tolist() == [0, 0]


@pytest.mark.parametrize("variable", TOTALS)
def test_a_reform_leaves_totals_unchanged_with_the_inputs_unset(unset, variable):
    baseline = values(unset.baseline, variable)
    assert baseline.sum() > 0
    assert np.array_equal(values(unset, variable), baseline)


def test_a_reform_leaves_the_weighted_change_at_zero_with_the_inputs_unset(unset):
    """firm_tax_change_total is 0 in any situation, so call its helper."""
    firms = _firms(unset)
    assert firms is not None and firms.count == len(FIRMS_WITHOUT_CERTIFICATES)
    for variable in ("firm_only_tax", CHARGE):
        change = _weighted_change(firms, _firms(unset.baseline), variable, YEAR)
        assert change == 0, variable


# With certificates, beside a household


@pytest.fixture(scope="module")
def sponsors():
    return Simulation(
        situation={
            "people": {
                "worker": {"age": {YEAR: 40}, "employment_income": {YEAR: 40_000}}
            },
            "benunits": {"benunit": {"members": ["worker"]}},
            "households": {"household": {"members": ["worker"]}},
            "firms": {name: sponsor(inputs) for name, inputs in SPONSORS.items()},
        },
        reform=REFORM,
    )


@pytest.mark.parametrize(
    "year,expected",
    [
        (2016, [0, 0, 0, 0]),
        # 14 x 1,000 + 40 x 500; 4 x 364 + 27 x 182; 10 x 364 + 40 x 182.
        (2017, [34_000, 6_370, 10_920, 0]),
        (2024, [34_000, 6_370, 10_920, 0]),
        # 254 days of 365 at the 2017 amounts, 111 at the 2025 amounts.
        (
            2025,
            [
                (34_000 * 254 + 44_880 * 111) / 365,
                (6_370 * 254 + 8_400 * 111) / 365,
                (10_920 * 254 + 14_400 * 111) / 365,
                0,
            ],
        ),
        # 14 x 1,320 + 40 x 660; 4 x 480 + 27 x 240; 10 x 480 + 40 x 240.
        (2026, [44_880, 8_400, 14_400, 0]),
        (2027, [44_880, 8_400, 14_400, 0]),
    ],
)
def test_charge_by_year(sponsors, year, expected):
    assert values(sponsors.baseline, CHARGE, year) == pytest.approx(expected)


def test_a_reform_moves_the_charge(sponsors):
    """Under the reform every sponsor pays 2,000 a certificate and 1,000 a
    further period."""
    reformed = values(sponsors, CHARGE)
    assert reformed == pytest.approx(
        [14 * 2_000 + 40 * 1_000, 4 * 2_000 + 27 * 1_000, 10 * 2_000 + 40 * 1_000, 0]
    )


def test_a_reform_before_its_start_leaves_2017_unchanged(sponsors):
    """The reform runs from 2020, so the day-weighted 2017 charge keeps the
    amounts as made."""
    assert np.array_equal(
        values(sponsors, CHARGE, 2017), values(sponsors.baseline, CHARGE, 2017)
    )


@pytest.mark.parametrize(
    "variable", ("gov_tax", "household_tax", "household_net_income")
)
def test_a_reform_moves_no_household_variable(sponsors, variable):
    assert np.array_equal(
        values(sponsors, variable), values(sponsors.baseline, variable)
    )


@pytest.mark.parametrize(
    "name,default",
    [
        ("firm_skills_charge_certificates", 0),
        ("firm_skills_charge_further_six_month_periods", 0),
        ("firm_in_small_companies_regime", False),
    ],
)
def test_inputs_are_hidden_firm_year_inputs_with_inert_defaults(name, default):
    variable = CountryTaxBenefitSystem().variables[name]
    assert variable.entity.key == "firm"
    assert variable.definition_period == "year"
    assert variable.hidden_input
    assert not variable.formulas
    assert variable.default_value == default
