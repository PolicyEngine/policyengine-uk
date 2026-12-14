"""Gate for the illustrative owner taxes of unincorporated firms.

firm_owner_personal_tax (income tax, Class 4 and Class 2 on a sole trader's
or partnership's profit, as the owner's only income) is a separate,
illustrative total. The owner's self_employment_income on the household side
already bears these taxes, so the owner taxes must never reach firm_tax,
firm_only_tax, firm_tax_change_total or firm_tax_incidence, or households
would be taxed twice. These tests check that structurally and under a reform
to the owner taxes, pin existing results, and check that the firm figure
matches the household one for an owner with no other income.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.variables.contrib.policyengine.firm.firm_tax_change_total import (
    _firms,
    _weighted_change,
)
from policyengine_uk.variables.gov.gov_tax import GOV_TAX_VARIABLES

YEAR = 2025
OWNER_PREFIX = "firm_owner"
OWNER_VARIABLES = (
    "firm_owner_trading_profit",
    "firm_owner_income_tax",
    "firm_owner_class_4_ni",
    "firm_owner_class_2_ni",
    "firm_owner_personal_tax",
)

# Raise the UK basic rate from 20% to 25% and the Class 4 main rate from 6% to
# 8%: both reach the owner taxes and the household taxes of the self-employed,
# and no firm_tax term.
OWNER_REFORM = {
    "gov.hmrc.income_tax.rates.uk[0].rate": {"2020-01-01.2035-12-31": 0.25},
    "gov.hmrc.national_insurance.class_4.contribution_scale[1].rate": {
        "2020-01-01.2035-12-31": 0.08
    },
}

# 2025-26: employer Class 1 15% above 5,000 a year per employee; Employment
# Allowance 10,500; VAT 20%, registration above 90,000; England small business
# multiplier 49.9p below a rateable value of 51,000, with small business rate
# relief only up to 15,000.
FIRMS = {
    # A sole trader with employees, VAT and business rates.
    "builder": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_employees": {YEAR: 4},
        "firm_paybill": {YEAR: 160_000},
        "firm_taxable_trading_profit": {YEAR: 90_000},
        "firm_rateable_value": {YEAR: 30_000},
        "firm_standard_rated_supplies": {YEAR: 200_000},
        "firm_input_vat": {YEAR: 10_000},
    },
    # A sole trader whose other firm taxes are all covered by allowances.
    "shop": {
        "firm_legal_form": {YEAR: "SOLE_TRADER"},
        "firm_employees": {YEAR: 2},
        "firm_paybill": {YEAR: 50_000},
        "firm_taxable_trading_profit": {YEAR: 70_000},
        "firm_rateable_value": {YEAR: 10_000},
        "firm_standard_rated_supplies": {YEAR: 85_000},
    },
    "company": {
        "firm_employees": {YEAR: 10},
        "firm_paybill": {YEAR: 400_000},
        "firm_taxable_trading_profit": {YEAR: 100_000},
    },
}
FIRM_NAMES = list(FIRMS)

HOUSEHOLD = {
    "people": {
        "trader": {"age": {YEAR: 45}, "self_employment_income": {YEAR: 48_000}},
        "employee": {"age": {YEAR: 40}, "employment_income": {YEAR: 32_000}},
    },
    "benunits": {"benunit": {"members": ["trader", "employee"]}},
    "households": {
        "household": {
            "members": ["trader", "employee"],
            "region": {YEAR: "EAST_MIDLANDS"},
        }
    },
}

HOUSEHOLD_VARIABLES = (
    "income_tax",
    "ni_class_4",
    "gov_tax",
    "household_tax",
    "household_net_income",
    "gov_balance",
    "household_benefits",
    "firm_tax_change_total",
    "firm_tax_incidence",
)


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


# Structural


def tree(system, name: str, seen=None) -> set:
    """Every variable reached from ``name`` through adds and subtracts."""
    seen = set() if seen is None else seen
    if name in seen:
        return seen
    seen.add(name)
    variable = system.variables[name]
    for terms in (variable.adds, variable.subtracts):
        if not terms:
            continue
        if isinstance(terms, str):
            terms = system.parameters(f"{YEAR}-01-01").get_child(terms)
        for term in terms:
            tree(system, term, seen)
    return seen


@pytest.fixture(scope="module")
def system():
    return CountryTaxBenefitSystem()


def test_owner_variables_exist(system):
    for name in OWNER_VARIABLES + ("firm_partners",):
        assert system.variables[name].entity.key == "firm"


@pytest.mark.parametrize("total", ["firm_tax", "firm_only_tax"])
def test_no_owner_variable_is_in_the_firm_totals(system, total):
    reached = tree(system, total)
    # The walk does reach the totals' terms, so an empty result is not
    # vacuous.
    assert "corporation_tax" in reached
    assert sorted(name for name in reached if name.startswith(OWNER_PREFIX)) == []


def test_the_walk_finds_an_owner_variable(system):
    assert "firm_owner_income_tax" in tree(system, "firm_owner_personal_tax")


# Under an owner-tax reform


@pytest.fixture(scope="module")
def reformed():
    return Simulation(situation={**HOUSEHOLD, "firms": FIRMS}, reform=OWNER_REFORM)


def test_reform_raises_the_owner_tax(reformed):
    before = values(reformed.baseline, "firm_owner_personal_tax")
    after = values(reformed, "firm_owner_personal_tax")
    sole_traders = [FIRM_NAMES.index("builder"), FIRM_NAMES.index("shop")]
    assert (after[sole_traders] > before[sole_traders]).all()
    assert after[FIRM_NAMES.index("company")] == 0


def test_reform_moves_the_households_self_employed_taxes(reformed):
    for variable in ("income_tax", "ni_class_4"):
        assert (
            values(reformed, variable).sum() > values(reformed.baseline, variable).sum()
        )


@pytest.mark.parametrize("variable", ["firm_tax", "firm_only_tax"])
def test_reform_leaves_firm_totals_unchanged(reformed, variable):
    assert np.array_equal(
        values(reformed, variable), values(reformed.baseline, variable)
    )


def test_reform_leaves_the_weighted_firm_only_tax_unchanged(reformed):
    """firm_tax_change_total is 0 in any situation, so call its helper."""
    firms = _firms(reformed)
    assert firms is not None and firms.count == len(FIRMS)
    change = _weighted_change(firms, _firms(reformed.baseline), "firm_only_tax", YEAR)
    assert change == 0


def test_reform_has_no_firm_incidence(reformed):
    assert values(reformed, "firm_tax_change_total").tolist() == [0]
    assert values(reformed, "firm_tax_incidence").tolist() == [0]


def test_reform_household_results_match_a_run_without_firms(reformed):
    without = Simulation(situation=HOUSEHOLD, reform=OWNER_REFORM)
    variables = HOUSEHOLD_VARIABLES + tuple(GOV_TAX_VARIABLES)
    mismatches = {
        variable: (values(without, variable), values(reformed, variable))
        for variable in variables
        if not np.array_equal(values(without, variable), values(reformed, variable))
    }
    assert not mismatches, mismatches


def owner_dataset() -> UKSingleYearDataset:
    """A dataset, where firm_tax_change_total is computed rather than 0."""
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [45, 40],
                "self_employment_income": [48_000.0, 0.0],
                "employment_income": [0.0, 32_000.0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "household_weight": [100.0, 200.0],
                "region": "LONDON",
                "rent": 0.0,
                "tenure_type": "OWNED_OUTRIGHT",
                "council_tax": 0.0,
                "corporate_sector_wealth": [100_000.0, 200_000.0],
            }
        ),
        firm=pd.DataFrame(
            {
                "firm_id": [1, 2, 3],
                "firm_weight": [5.0, 7.0, 11.0],
                "firm_legal_form": ["SOLE_TRADER", "PARTNERSHIP", "COMPANY"],
                "firm_partners": [1, 3, 1],
                "firm_taxable_trading_profit": [60_000.0, 240_000.0, 100_000.0],
                "firm_paybill": [0.0, 300_000.0, 400_000.0],
                "firm_employees": [0.0, 8.0, 10.0],
            }
        ),
        fiscal_year=YEAR,
    )


def test_dataset_reform_has_no_firm_incidence():
    simulation = Microsimulation(dataset=owner_dataset(), reform=OWNER_REFORM)
    before = values(simulation.baseline, "firm_owner_personal_tax")
    after = values(simulation, "firm_owner_personal_tax")
    assert (after[:2] > before[:2]).all()
    assert values(simulation, "firm_tax_change_total").tolist() == [0, 0]
    assert values(simulation, "firm_tax_incidence").tolist() == [0, 0]


def test_dataset_change_total_sees_a_firm_only_reform():
    """Control: on the same dataset a corporation tax reform does reach
    firm_tax_change_total, so the zeros above are not a dead path."""
    simulation = Microsimulation(
        dataset=owner_dataset(),
        reform={"gov.hmrc.corporation_tax.main_rate": {"2020-01-01.2035-12-31": 0.3}},
    )
    assert (values(simulation, "firm_tax_change_total") != 0).all()


# Existing users


@pytest.fixture(scope="module")
def baseline():
    return Simulation(situation={**HOUSEHOLD, "firms": FIRMS})


def test_sole_trader_firm_tax_is_pinned(baseline):
    # Builder: employer NI (160,000 - 4 x 5,000) x 15% = 21,000 less the
    # 10,500 allowance = 10,500; VAT 20% x 200,000 - 10,000 = 30,000;
    # business rates 30,000 x 49.9p = 14,970. Total 55,470.
    # Shop: employer NI 6,000 within the allowance, rates relieved in full,
    # under the VAT threshold: 0.
    firm_tax = values(baseline, "firm_tax")
    assert firm_tax[FIRM_NAMES.index("builder")] == pytest.approx(55_470, abs=0.01)
    assert firm_tax[FIRM_NAMES.index("shop")] == 0
    # The owner tax is there, just not in firm_tax.
    owner_tax = values(baseline, "firm_owner_personal_tax")
    assert owner_tax[FIRM_NAMES.index("builder")] > 0
    assert owner_tax[FIRM_NAMES.index("shop")] > 0


def test_company_has_no_owner_tax(baseline):
    for variable in OWNER_VARIABLES:
        assert values(baseline, variable)[FIRM_NAMES.index("company")] == 0
    assert values(baseline, "corporation_tax")[FIRM_NAMES.index("company")] > 0


# Parity with the household side


@pytest.mark.parametrize("year", [2023, 2025])
@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
@pytest.mark.parametrize("profit", [30_000, 60_000, 110_000, 200_000])
def test_owner_tax_matches_the_household_side(year, region, profit):
    """An adult whose only income is a self-employment profit pays, on the
    household side, what firm_owner_personal_tax gives a sole trader with
    the same profit."""
    simulation = Simulation(
        situation={
            "people": {
                "owner": {
                    "age": {year: 40},
                    "self_employment_income": {year: profit},
                }
            },
            "benunits": {"benunit": {"members": ["owner"]}},
            "households": {
                "household": {"members": ["owner"], "region": {year: region}}
            },
            "firms": {
                "business": {
                    "firm_legal_form": {year: "SOLE_TRADER"},
                    "firm_region": {year: region},
                    "firm_taxable_trading_profit": {year: profit},
                }
            },
        }
    )
    # Like for like: the household side applies no trading allowance here.
    assert values(simulation, "trading_allowance_deduction", year).tolist() == [0]
    household = sum(
        values(simulation, variable, year)[0]
        for variable in ("income_tax", "ni_class_4", "ni_class_2")
    )
    firm = values(simulation, "firm_owner_personal_tax", year)[0]
    assert household > 0
    assert firm == pytest.approx(household, abs=1)
