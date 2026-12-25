"""Throwaway helpers. Not for the pull request."""

import numpy as np


def outcome(simulation, name, period):
    try:
        return np.array(simulation.calculate(name, period))
    except Exception as error:  # the same failure counts as the same outcome
        return f"{type(error).__name__}"


def different(first, second, year, names=None):
    bad, good = [], 0
    variables = first.tax_benefit_system.variables
    for name in names or sorted(variables):
        unit = variables[name].definition_period
        period = f"{year}-05" if str(unit) == "month" else year
        a, b = outcome(first, name, period), outcome(second, name, period)
        if isinstance(a, str) or isinstance(b, str):
            if not (isinstance(a, str) and isinstance(b, str) and a == b):
                bad.append((name, str(a)[:60], str(b)[:60]))
            continue
        same = a.dtype == b.dtype and a.shape == b.shape
        if same and a.dtype.kind in "fc":
            same = a.tobytes() == b.tobytes()
        elif same:
            same = bool((a == b).all())
        good += same
        if not same:
            bad.append((name, a.tolist(), b.tolist()))
    return bad, good


NAMES = [
    "employment_income",
    "income_tax",
    "national_insurance",
    "universal_credit",
    "child_benefit",
    "vat",
    "household_net_income",
    "hbai_household_net_income",
    "region",
    "would_claim_uc",
    "capital_gains_tax",
    "state_pension",
]


