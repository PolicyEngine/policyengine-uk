"""Throwaway: drawn lever settings through whole simulations."""

import random

import pytest

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.tests.test_triple_lock_properties import (
    SERIES,
    baseline_levers,
    by_hand,
)
from policyengine_uk.tests.test_triple_lock_statutory_inputs import (
    INPUTS,
    PENSIONER,
    TRIPLE_LOCK,
)

GEN = "gov.economic_assumptions.yoy_growth.triple_lock"


@pytest.mark.parametrize("seed", range(120))
def test_draw(seed):
    r = random.Random(seed)
    name = r.choice(list(SERIES))
    earnings, cpi = SERIES[name]
    start, length = r.choice([2027, 2029, 2030, 2031, 2034]), r.choice([1, 2, 5, 100])
    names = {
        "active": [True, False, False],
        "outturn": [None, None, 0, 50, -10],
        "minimum_rate": [-20, 0, 25, 30],
        "include_earnings": [True, False],
        "include_inflation": [True, False],
        "earnings_path_guarantee": [True, False],
    }
    setting = {k: r.choice(v) for k, v in names.items() if r.random() < 0.7}
    if setting.get("outturn", 0) is None:
        setting.pop("outturn")
    levers = [
        {**baseline_levers(y), **(setting if start <= y < start + length else {})}
        for y in range(2027, 2041)
    ]
    generated = r.choice([None, None, 2030, 2032])
    changes = {
        f"{TRIPLE_LOCK}.{k}": {
            f"year:{start}-01-01:{length}": v / 1000
            if k in ("outturn", "minimum_rate")
            else v
        }
        for k, v in setting.items()
    }
    changes[f"{INPUTS}.awe_total_pay_may_july"] = {
        str(2026 + i): e / 1000 for i, e in enumerate(earnings)
    }
    changes[f"{INPUTS}.cpi_september"] = {
        str(2026 + i): c / 1000 for i, c in enumerate(cpi)
    }
    if generated:
        changes[GEN] = {str(generated): 0.07}
    if r.random() < 0.5:
        sim = Simulation(
            situation=PENSIONER,
            scenario=Scenario(parameter_changes=changes, applied_before_data_load=True),
        )
    else:
        sim = Simulation(situation=PENSIONER, reform=changes)
    p = sim.tax_benefit_system.parameters
    sp = p.gov.dwp.state_pension
    series = p.gov.economic_assumptions.yoy_growth.triple_lock
    if generated:
        # The set rate is paid; every other year's percentage is the rule's.
        assert series(f"{generated}-01-01") == pytest.approx(0.07)
        changes.pop(GEN)
        other = Simulation(situation=PENSIONER, reform=changes)
        plain = other.tax_benefit_system.parameters.gov.economic_assumptions
        for y in range(2027, 2041):
            if y != generated:
                assert series(f"{y}-01-01") == plain.yoy_growth.triple_lock(
                    f"{y}-01-01"
                )
        sp = other.tax_benefit_system.parameters.gov.dwp.state_pension
    for scheme, pence in (("new_state_pension", 24130), ("basic_state_pension", 18490)):
        rate = getattr(sp, scheme).amount
        model = [round(rate(f"{y}-06-01") * 100, 6) for y in range(2027, 2041)]
        assert model == by_hand(pence, earnings, cpi, levers), (setting, start, length)
