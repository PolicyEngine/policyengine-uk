"""Statutory costs that are not taxes (#3055 follow-up).

``firm_statutory_cost`` sums the minimum wage cost, the auto-enrolment
contribution, statutory pay less recovery, protective awards and packaging
extended producer responsibility fees. None of its terms is a term of
``firm_tax``, ``firm_only_tax`` or ``firm_borne_tax``, so supplying their
inputs or reforming their rules must leave those totals and
``firm_tax_change_total`` alone. ``firm_tax_change_total`` needs a dataset, so
the tests that read it build one.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset

YEAR = 2026
ALWAYS = "2020-01-01.2035-12-31"
FIRM_WEIGHTS = [5.0, 7.0]
TOTAL = "firm_statutory_cost"
TERMS = (
    "firm_minimum_wage_cost",
    "firm_auto_enrolment_employer_contribution",
    "firm_statutory_payments_net_cost",
    "firm_protective_award_cost",
    "firm_packaging_epr_fee",
    "firm_statutory_redundancy_pay",
    "firm_guarantee_pay",
    "firm_suspension_pay",
    "firm_redundancy_time_off_pay",
    "firm_agricultural_wage_cost",
)
TAX_TOTALS = ("firm_tax", "firm_only_tax", "firm_borne_tax")

# The minimum wage block raises firm_paybill_after_minimum_wage, which the
# apprenticeship levy and employer National Insurance read, so it moves
# firm_tax by design; it is kept apart from the new inputs.
MINIMUM_WAGE_INPUTS = {
    "firm_low_paid_hours": 10_000,
    "firm_low_paid_paybill": 100_000,
}
# The inputs of the terms added with firm_statutory_cost, all non-zero in
# 2026-27.
STATUTORY_INPUTS = {
    "firm_ssp_weeks": 10,
    "firm_ssp_waiting_weeks": 2,
    "firm_ssp_normal_weekly_earnings": 500,
    "firm_smp_weeks_at_earnings_related_rate": 6,
    "firm_smp_weeks_at_prescribed_rate": 33,
    "firm_smp_normal_weekly_earnings": 600,
    "firm_protective_award_employees": 10,
    "firm_protective_award_days": 120,
    "firm_protective_award_weekly_pay": 700,
    "firm_packaging_household_tonnes_plastic": 100,
    "firm_redundancy_service_years_22_to_40": 10,
    "firm_redundancy_weekly_pay": 800,
    "firm_guarantee_pay_days": 5,
    "firm_guarantee_pay_daily_pay": 50,
    "firm_medical_suspension_pay": 1_000,
    "firm_redundancy_time_off_employees": 2,
    "firm_agricultural_scotland_hours": 1_000,
    "firm_agricultural_scotland_pay": 12_000,
}
COMPANY = {
    "firm_taxable_trading_profit": 1_000_000,
    "firm_paybill": 2_000_000,
    "firm_employees": 50,
    "firm_turnover": 3_000_000,
}


def values(simulation, variable, year=YEAR):
    return np.asarray(simulation.calculate(variable, year), dtype=float)


def situation(inputs):
    return {
        "firms": {"company": {name: {YEAR: value} for name, value in inputs.items()}}
    }


def dataset(firm_columns=None) -> UKSingleYearDataset:
    """Two households and two companies: one with 1,000,000 of profits and,
    if ``firm_columns`` supplies them, statutory cost inputs, and one with
    40,000 of profits."""
    firm = pd.DataFrame(
        {
            "firm_id": [1, 2],
            "firm_weight": FIRM_WEIGHTS,
            "firm_taxable_trading_profit": [1_000_000.0, 40_000.0],
            "firm_paybill": [2_000_000.0, 100_000.0],
            "firm_employees": [50, 4],
            "firm_turnover": [3_000_000.0, 200_000.0],
            **(firm_columns or {}),
        }
    )
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_benunit_id": [1, 2],
                "person_household_id": [1, 2],
                "age": [30, 50],
                "employment_income": [20_000.0, 60_000.0],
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
        firm=firm,
        fiscal_year=YEAR,
    )


def statutory_columns():
    """The statutory inputs for the first firm only."""
    return {name: [float(value), 0.0] for name, value in STATUTORY_INPUTS.items()}


# The aggregate


def test_total_is_the_sum_of_its_terms():
    simulation = Simulation(
        situation=situation(
            {
                **COMPANY,
                **MINIMUM_WAGE_INPUTS,
                **STATUTORY_INPUTS,
                # The agricultural wage shortfall counts only in its nation.
                "firm_region": "SCOTLAND",
            }
        )
    )
    terms = [values(simulation, term)[0] for term in TERMS]
    assert all(term != 0 for term in terms)
    assert values(simulation, TOTAL)[0] == pytest.approx(sum(terms), abs=0.05)


def test_total_lists_exactly_its_terms():
    variables = CountryTaxBenefitSystem().variables
    assert sorted(variables[TOTAL].adds) == sorted(TERMS)


def test_no_term_is_in_a_tax_total():
    variables = CountryTaxBenefitSystem().variables
    new_terms = set(TERMS) | {TOTAL}
    for total in TAX_TOTALS:
        listed = set(variables[total].adds or []) | set(
            variables[total].subtracts or []
        )
        assert not listed & new_terms, total


@pytest.mark.parametrize("total", TAX_TOTALS)
def test_statutory_inputs_leave_the_tax_totals_alone(total):
    without = Simulation(situation=situation(COMPANY))
    with_inputs = Simulation(situation=situation({**COMPANY, **STATUTORY_INPUTS}))
    assert values(with_inputs, TOTAL)[0] > values(without, TOTAL)[0]
    assert values(with_inputs, total).tolist() == values(without, total).tolist()


@pytest.mark.parametrize(
    "reform",
    [
        {"gov.hmrc.statutory_payments.ssp.waiting_days_apply": {ALWAYS: True}},
        {"gov.hmrc.statutory_payments.recovery.standard_rate": {ALWAYS: 0.5}},
        {
            "gov.dbt.employment_rights.collective_redundancy"
            ".protective_award_maximum_days": {ALWAYS: 30}
        },
        {"gov.defra.packaging_epr.disposal_fee.amber.plastic": {ALWAYS: 1_000}},
    ],
    ids=["ssp_waiting_days", "recovery_rate", "protective_award", "epr_fee"],
)
def test_a_statutory_cost_reform_moves_the_total_and_not_the_tax_change(reform):
    simulation = Microsimulation(dataset=dataset(statutory_columns()), reform=reform)
    assert values(simulation, TOTAL)[0] != pytest.approx(
        values(simulation.baseline, TOTAL)[0]
    )
    assert values(simulation, "firm_tax_change_total").tolist() == [0, 0]
    for total in TAX_TOTALS:
        assert (
            values(simulation, total).tolist()
            == values(simulation.baseline, total).tolist()
        )


# Years before the statutory payment parameters


@pytest.mark.parametrize("year", [2015, 2019])
def test_total_computes_with_default_inputs_in_early_years(year):
    """Every new input at its default: no family pay, so the recovery never
    reads the previous year's parameters, and the total is the minimum wage
    and auto-enrolment terms alone."""
    simulation = Simulation(
        situation={
            "firms": {
                "company": {
                    "firm_paybill": {year: 400_000},
                    "firm_employees": {year: 10},
                }
            }
        }
    )
    total = values(simulation, TOTAL, year)
    expected = values(simulation, "firm_minimum_wage_cost", year) + values(
        simulation, "firm_auto_enrolment_employer_contribution", year
    )
    assert total == pytest.approx(expected, abs=0.01)
    assert values(simulation, "firm_statutory_payments_recovered", year).tolist() == [0]
