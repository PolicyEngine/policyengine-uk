import sys

import numpy as np
from policyengine_core import periods

from policyengine_uk import Simulation
from policyengine_uk.tests.test_cps_marriage_tax_reforms import (
    BASELINE_DEBIT,
    EXPANDED,
    NEUTRAL,
    baseline_marriage_allowance_debit,
    changes,
    couple,
    households,
)


def test_debug():
    sys.setrecursionlimit(20_000)
    year = 2026
    situation = households(
        couple(year, 60_000, 60_000, child_age=5),
        couple(
            year,
            {
                "employment_income": 120_000,
                "property_income": 4_000,
                "property_rental_income": 4_000,
                "property_finance_costs": 2_500,
            },
            30_000,
        ),
    )
    baseline = Simulation(situation=situation)
    simulation = Simulation(situation=situation, reform=changes({**EXPANDED, **NEUTRAL}))
    for variant in (baseline, simulation):
        variant.set_input(
            "makes_marriage_allowance_election",
            year,
            [False, False, False, True, False, False],
        )
        variant.set_input(
            "marriage_allowance_relinquished", year, [0, 0, 0, 1_260, 0, 0]
        )
    aggregate = baseline.calculate("allowances", year)
    debit = baseline_marriage_allowance_debit(baseline, year)
    simulation.set_input("allowances", year, aggregate)
    simulation.set_input(BASELINE_DEBIT, year, debit)
    out = []
    formula = simulation.tax_benefit_system.get_variable(
        "uses_property_allowance"
    ).get_formula(periods.period(year))
    g = formula.__globals__

    def depth():
        n, f = 0, sys._getframe()
        chain = []
        while f:
            n += 1
            c = f.f_code
            if c.co_name in ("with_route", "joint_tax", "tax_position"):
                chain.append(c.co_name)
            f = f.f_back
        return n, chain[::-1]

    for name in ("with_route", "route_being_compared"):
        if name not in g:
            continue

        def wrap(real, name=name):
            def recorder(*args, **kwargs):
                where = depth()
                result = real(*args, **kwargs)
                extra = ""
                if name == "route_being_compared":
                    sim, period = args[0].simulation, args[1]
                    c = getattr(sim, g["COMPARED_ROUTE"], None)
                    extra = (sim.branch_name, result[0].tolist())
                    if c is not None:
                        order = np.argsort(c.people)
                        pos = order[
                            np.searchsorted(c.people, args[0].ids, sorter=order)
                        ]
                        extra += (
                            c.nested,
                            c.system is sim.tax_benefit_system,
                            {
                                v: (x[pos].tolist(), args[0](v, period).tolist())
                                for v, x in c.inputs.items()
                                if np.any(np.asarray(args[0](v, period)) != x[pos])
                            },
                        )
                out.append(f"{name} depth {where} {extra}")
                return result

            return recorder

        g[name] = wrap(g[name])
    tax = simulation.calculate("income_tax", year)[3:].tolist()
    raise AssertionError(str(tax) + "\n" + "\n".join(o[:900] for o in out[:30]) + f"\n{len(out)}")
