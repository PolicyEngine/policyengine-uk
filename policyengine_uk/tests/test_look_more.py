"""Throwaway: fresh systems, labour supply, tracing and marginal rates."""

import numpy as np
from policyengine_uk import CountryTaxBenefitSystem, Simulation
from test_look_car import C1, TENTH, situation, without
from policyengine_uk.utils.employer_ni import _definition

LSR = "gov.simulation.labour_supply_responses."
SPAN = "2015-01-01.2035-12-31"
RESPONSES = {
    LSR + "income_elasticity": {SPAN: -0.05},
    LSR + "substitution_elasticity": {SPAN: 0.25},
}


def test_look():
    lines = []
    one, two = CountryTaxBenefitSystem(), CountryTaxBenefitSystem()
    differ = [
        name
        for name in one.variables
        if _definition(one.variables[name]) != _definition(two.variables[name])
    ]
    lines.append(f"{len(one.variables)} variables, defined differently: {differ[:10]}")
    names = [
        "employment_income",
        "employment_income_behavioral_response",
        "employer_ni_fixed_employer_cost_change",
        "employer_cost",
        "marginal_tax_rate",
        "marginal_tax_rate_wrt_employer_cost",
    ]
    for label, reform in {
        "tenth": TENTH,
        "tenth + lsr": (TENTH, RESPONSES),
        "removed + lsr": (without(C1), RESPONSES),
        "lsr": RESPONSES,
    }.items():
        for trace in (False, True):
            for order in (names, names[::-1]):
                simulation = Simulation(
                    situation=situation(2030, 0 if "tenth" in label else 50_000),
                    reform=reform,
                    trace=trace,
                )
                found = {}
                for name in order:
                    try:
                        found[name] = f"{simulation.calculate(name, 2030).item():.4f}"
                    except Exception as error:
                        found[name] = f"{type(error).__name__}"
                lines.append(
                    f"{label} trace={trace}: " + " ".join(found[name] for name in names)
                )
    raise AssertionError("\n" + "\n".join(lines))
