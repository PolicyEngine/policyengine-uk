"""Throwaway look at a few households."""
import time
import numpy as np
import pytest
from policyengine_uk import Simulation
from policyengine_uk.utils.rule_comparison import same_rules
from policyengine_uk.tests.test_employer_ni_comparison_inputs import *


def test_look():
    out = []
    s = Simulation(situation=household())
    t = time.time()
    same = same_rules(s.tax_benefit_system, s.current_law_system)
    out.append(("same_rules unreformed", same, time.time() - t))
    reform = {
        **OTHER_REFORM,
        "gov.contrib.policyengine.employer_ni.employee_incidence": {FROM_2030: 0.5},
    }
    a = Simulation(dataset=dataset(0), reform=reform)
    a.set_input("employment_income", 2030, [90_000, 60_000])
    for n in ["employment_income", "baseline_employer_cost", "adjusted_employer_cost",
              "employer_ni_response_consumer_incidence", "employer_ni_response_capital_incidence", CHANGE]:
        out.append((n, list(a.calculate(n, 2030))))
    growth = {"gov.economic_assumptions.yoy_growth.obr.consumer_price_index": {"2029-01-01.2030-12-31": 0.2}}
    for r in (growth, None):
        b = Simulation(situation=household(2028), reform=r)
        for n in ["company_car_list_price", "ni_class_1a", CHANGE, "baseline_employer_cost", "adjusted_employer_cost"]:
            out.append((bool(r), n, b.calculate(n, 2030).item(), b.baseline.calculate(n, 2030).item()))
    raise AssertionError("\n".join(map(str, out)))
