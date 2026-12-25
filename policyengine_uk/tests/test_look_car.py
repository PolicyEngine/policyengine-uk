"""Throwaway: prints figures by failing."""

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.model_api import YEAR, Person, Reform, Variable
from policyengine_uk.scenarios.company_car_tax_rise_2030 import (
    COMPANY_CAR_TAX_RISE_2030 as RISE,
)

NAMES = {
    "pay": "employment_income",
    "change": "employer_ni_fixed_employer_cost_change",
    "base": "baseline_employer_cost",
    "adj": "adjusted_employer_cost",
    "cost": "employer_cost",
    "c1": "ni_class_1_employer",
    "c1a": "ni_class_1a",
}


def situation(year, price, **more):
    person = {
        "age": 40,
        "employment_income": 40_000,
        "company_car_list_price": price,
        "company_car_co2_emissions": 0,
        "company_car_fuel_type": "ELECTRIC",
        **more,
    }
    return {
        "people": {"person": {k: {year: v} for k, v in person.items()}},
        "benunits": {"benunit": {"members": ["person"]}},
        "households": {"household": {"members": ["person"]}},
    }


def without(*names):
    class reform(Reform):
        def apply(self):
            for name in names:
                self.neutralize_variable(name)

    return reform


def formula_of(name, function):
    new = type(
        name,
        (Variable,),
        {
            "entity": Person,
            "definition_period": YEAR,
            "value_type": float,
            "label": name,
            "formula": lambda person, period, parameters: function(person, period),
        },
    )

    class reform(Reform):
        def apply(self):
            self.update_variable(new)

    return reform


def show(simulation, year=2030):
    out = []
    for short, name in NAMES.items():
        try:
            out.append(f"{short}={simulation.calculate(name, year).item():.2f}")
        except Exception as error:
            out.append(f"{short}={type(error).__name__}")
    return " ".join(out)


def built(reform, year=2030, price=50_000, **more):
    return show(
        Simulation(situation=situation(year, price, **more), reform=reform), year
    )


def late(reform, start=0, then=50_000, how="set"):
    simulation = Simulation(situation=situation(2030, start))
    if how == "set":
        simulation.set_input("company_car_list_price", 2030, [then])
    else:
        simulation.delete_arrays("company_car_list_price")
    first = simulation.calculate("ni_class_1a", 2030).item()
    simulation.apply_reform(reform)
    return f"first1a={first:.2f} " + show(simulation)


def weighted(reform):
    shares = {
        "gov.contrib.policyengine.employer_ni.employee_incidence": {
            "2030-01-01.2030-12-31": 0
        }
    }
    data = UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "person_benunit_id": [1, 2, 3],
                "person_household_id": [1, 2, 3],
                "age": [40, 45, 50],
                "employment_income": [40_000, 80_000, 60_000],
                "company_car_list_price": [50_000, 50_000, 0],
                "company_car_co2_emissions": [0, 0, 0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": [1, 2, 3]}),
        household=pd.DataFrame(
            {
                "household_id": [1, 2, 3],
                "household_weight": [2, 3, 4],
                "region": ["LONDON", "WALES", "LONDON"],
                "council_tax": [0, 0, 0],
                "tenure_type": ["OWNED_OUTRIGHT"] * 3,
                "rent": [0, 0, 0],
                "corporate_wealth": [10_000, 60_000, 30_000],
                "food_and_non_alcoholic_beverages_consumption": [3_000, 8_000, 5_000],
            }
        ),
        fiscal_year=2030,
    )
    simulation = Simulation(dataset=data, reform=(*reform, shares))
    weight = simulation.calculate("person_weight", 2030)
    total = lambda sim, name: float(
        (np.asarray(sim.calculate(name, 2030)) * weight).sum()
    )
    return (
        f"actual={total(simulation, 'employer_cost') - total(simulation.baseline, 'employer_cost'):.2f} "
        f"rebuilt={total(simulation, 'adjusted_employer_cost') - total(simulation, 'baseline_employer_cost'):.2f} "
        f"consumer={total(simulation, 'employer_ni_response_consumer_incidence'):.2f} "
        f"capital={total(simulation, 'employer_ni_response_capital_incidence'):.2f}"
    )


C1, CAR = "ni_class_1_employer", "company_car_list_price"
ZERO = formula_of(C1, lambda person, period: person("age", period) * 0)
FLAT = formula_of(C1, lambda person, period: person("employment_income", period) * 0.2)
TENTH = formula_of(
    "benefits_in_kind", lambda person, period: person("employment_income", period) * 0.1
)
APPRENTICE = formula_of(
    "is_apprentice", lambda person, period: person("employment_income", period) < 50_000
)


def abolish(name):
    from policyengine_core.parameters import Parameter, ParameterNode

    class reform(Reform):
        def apply(self):
            gov = self.parameters.gov
            if "abolitions" not in gov.children:
                gov.add_child("abolitions", ParameterNode("gov.abolitions", data={}))
            gov.abolitions.add_child(
                name,
                Parameter(
                    f"gov.abolitions.{name}", data={"values": {"2015-01-01": True}}
                ),
            )

    return reform


CASES = {
    "A car at start, neutralized": lambda: built(without(CAR)),
    "A car late, neutralized": lambda: late(without(CAR)),
    "A car late, abolished": lambda: late(abolish(CAR)),
    "A car deleted, neutralized": lambda: late(without(CAR), 50_000, how="delete"),
    "A car sold for dearer, neutralized": lambda: late(without(CAR), 20_000),
    "B c1 neutralized": lambda: built(without(C1)),
    "B c1 neutralized + rise": lambda: built((without(C1), RISE)),
    "B c1 abolished": lambda: built(abolish(C1)),
    "B c1 formula 0": lambda: built(ZERO),
    "B c1 formula 0 + rise": lambda: built((ZERO, RISE)),
    "B c1 formula 20%": lambda: built(FLAT),
    "B ni_employer neutralized": lambda: built(without("ni_employer")),
    "B c1 and 1a neutralized": lambda: built(without(C1, "ni_class_1a")),
    "B 1a neutralized": lambda: built(without("ni_class_1a")),
    "B weighted c1": lambda: weighted((without(C1),)),
    "B weighted c1 + rise": lambda: weighted((without(C1), RISE)),
    "B weighted rise": lambda: weighted((RISE,)),
    "C benefit 10% of pay 2026": lambda: built(TENTH, 2026, 0),
    "C benefit 10% of pay 2030": lambda: built(TENTH, 2030, 0),
    "C apprentice under 50k": lambda: built(APPRENTICE, 2030, 0, age=23),
    "0 rise": lambda: built(RISE),
    "0 no reform": lambda: built(None),
}


@pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
def test_look():
    lines = []
    for name, case in CASES.items():
        try:
            lines.append(f"{name}: {case()}")
        except Exception as error:
            lines.append(f"{name}: {type(error).__name__} {str(error)[:150]!r}")
    raise AssertionError("\n" + "\n".join(lines))
