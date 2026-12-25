"""Throwaway: fingerprints of results over drawn people, printed by failing."""

import hashlib

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    COMPANY_CAR_TAX_RISE_2030 as RISE,
)

NI = "gov.hmrc.national_insurance.class_1."
SPAN = "2015-01-01.2035-12-31"
PE = "gov.contrib.policyengine.employer_ni."
LSR = "gov.simulation.labour_supply_responses."
REFORMS = {
    "none": None,
    "rise": RISE,
    "rate": {NI + "employer_scale[1].rate": {SPAN: 0.17}},
    "threshold": {NI + "employer_scale[1].threshold": {SPAN: 150}},
    "exempt": {PE + "exempt_employer_pension_contributions": {SPAN: True}},
    "taper": {"gov.dwp.universal_credit.means_test.reduction_rate": {SPAN: 0.4}},
    "shares": {
        NI + "employer_scale[1].rate": {SPAN: 0.17},
        PE + "employee_incidence": {SPAN: 0.4},
    },
    "none on pay": {
        NI + "employer_scale[1].rate": {SPAN: 0.17},
        PE + "employee_incidence": {SPAN: 0},
    },
    "labour supply": {
        NI + "employer_scale[1].rate": {SPAN: 0.17},
        LSR + "income_elasticity": {SPAN: -0.05},
        LSR + "substitution_elasticity": {SPAN: 0.25},
    },
}
NAMES = [
    "employer_ni_fixed_employer_cost_change",
    "employment_income",
    "baseline_employer_cost",
    "adjusted_employer_cost",
    "employer_cost",
    "ni_employer",
    "ni_class_1a",
    "employer_ni_response_consumer_incidence",
    "employer_ni_response_capital_incidence",
    "income_tax",
    "household_net_income",
    "gov_balance",
]


def data(year, count=400):
    draw = np.random.default_rng(year)
    ids = np.arange(1, count + 1)
    pay = np.where(draw.random(count) < 0.1, 0, draw.uniform(0, 120_000, count))
    person = dict(
        person_id=ids,
        person_benunit_id=ids,
        person_household_id=ids,
        age=draw.integers(14, 80, count),
        employment_income=pay,
        company_car_list_price=np.where(
            draw.random(count) < 0.5, 0, draw.uniform(8_000, 90_000, count)
        ),
        company_car_co2_emissions=draw.choice([0, 30, 90, 150], count),
        employer_pension_contributions=pay * draw.choice([0, 0.03, 0.1], count),
        pension_contributions_via_salary_sacrifice=pay * draw.choice([0, 0.05, 0.1], count),
        is_apprentice=draw.random(count) < 0.1,
    )
    return UKSingleYearDataset(
        person=pd.DataFrame(person),
        benunit=pd.DataFrame({"benunit_id": ids}),
        household=pd.DataFrame(
            {
                "household_id": ids,
                "household_weight": draw.uniform(1, 5, count),
                "region": draw.choice(["LONDON", "WALES", "SCOTLAND"], count),
                "council_tax": 1_500,
                "tenure_type": "RENT_PRIVATELY",
                "rent": draw.uniform(3_000, 12_000, count),
                "corporate_wealth": draw.uniform(0, 90_000, count),
                "food_and_non_alcoholic_beverages_consumption": draw.uniform(
                    2_000, 9_000, count
                ),
            }
        ),
        fiscal_year=year,
    )


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
@pytest.mark.parametrize("name", REFORMS)
def test_look(name):
    lines = []
    for reform in (REFORMS[name],):
        line = []
        for year in (2017, 2022, 2026, 2030):
            for late in (False, True):
                simulation = Simulation(dataset=data(year), reform=reform)
                if late:
                    prices = simulation.calculate("company_car_list_price", year)
                    simulation.set_input(
                        "company_car_list_price", year, np.asarray(prices)[::-1].copy()
                    )
                    ages = simulation.calculate("age", year)
                    simulation.set_input("age", year, np.asarray(ages)[::-1].copy())
                digest = hashlib.sha256()
                for variable in NAMES:
                    values = np.asarray(simulation.calculate(variable, year))
                    digest.update(values.tobytes())
                pay = np.asarray(simulation.calculate(NAMES[0], year), dtype=float).sum()
                line.append(f"{digest.hexdigest()[:8]}({pay:.0f})")
        lines.append(f"{name}: " + " ".join(line))
    raise AssertionError("\n" + "\n".join(lines))
