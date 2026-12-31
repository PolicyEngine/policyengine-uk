"""Three households from an outside reading, printed on purpose by failing."""

import traceback

import numpy as np
import pytest

from policyengine_uk import Scenario, Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
Y = 2026
RATE = "gov.dwp.universal_credit.means_test.reduction_rate"
PROTECTED = "gov.dwp.universal_credit.rebalancing.protected_health_element"


def homes(people, regions=None):
    n = len(people)
    return {
        "people": {str(i): {k: {Y: v} for k, v in p.items()} for i, p in enumerate(people)},
        "benunits": {str(i): {"members": [str(i)], "uc_deduction_random_draw": {Y: 0.2}} for i in range(n)},
        "households": {str(i): {"members": [str(i)], "region": {Y: "LONDON"}} for i in range(n)},
    }


def show(name, make):
    try:
        sim = make()
        d = np.asarray(sim.calculate("uc_deductions", Y)).tolist()
        u = np.asarray(sim.calculate("universal_credit", Y)).tolist()
        return f"RESULT {name}: deductions {[round(x, 2) for x in d]} UC {[round(x, 2) for x in u]}"
    except Exception as e:
        return f"RESULT {name}: STOPS {type(e).__name__}: {str(e)[:160]} at {traceback.extract_tb(e.__traceback__)[-1].name}"


def category():
    store = lambda s: s.set_input("tenure_type", Y, np.array(["RENT_FROM_COUNCIL"] * 2))
    sim = Simulation(situation=homes([dict(age=35)] * 2), scenario=Scenario(simulation_modifier=store))
    sim.set_input("tenure_type", Y, np.array(["OWNED_OUTRIGHT", "RENT_FROM_COUNCIL"]))
    return sim


def couple(fresh=False):
    s = homes([dict(age=35, employment_income=6000), dict(age=35, employment_income=8000)])
    s["benunits"] = {"0": {"members": ["0", "1"], "is_married": {Y: True}, "uc_deduction_random_draw": {Y: 0.2}, "uc_latent_deduction_rate": {Y: 0.10}}}
    s["households"] = {"0": {"members": ["0", "1"], "region": {Y: "LONDON"}}}
    if fresh:
        s["people"]["0"]["employment_income"] = {Y: 8000}
        s["people"]["1"]["employment_income"] = {Y: 5000}
    store = lambda x: x.set_input("employment_income", Y, [8000, 7000] if fresh else [5000, 7000])
    sim = Simulation(situation=s, scenario=Scenario(parameter_changes={RATE: 0.40}, simulation_modifier=store))
    if not fresh:
        sim.set_input("employment_income_before_lsr", Y, [8000, 5000])
        sim.set_input("employment_income", Y, [8000, 7000])
    return sim


def health(n=1, entered=False, first=None):
    p = dict(age=35, private_pension_income=11000, uc_limited_capability_for_WRA=True)
    s = homes([p] * n)
    for b in s["benunits"].values():
        b["uc_receives_new_claimant_health_element"] = {Y: False}
        if entered:
            b["uc_LCWRA_element"] = {Y: 7200}
    sim = Simulation(situation=s, reform={PROTECTED: {"2026-01-01.2100-12-31": 600}})
    if not entered:
        e = np.array(sim.calculate("uc_LCWRA_element", Y))
        if first is not None:
            e[0] = first
        sim.set_input("uc_LCWRA_element", Y, e)
    return sim


def test_show():
    raise AssertionError("\n" + "\n".join([
        show("category", category),
        show("couple edited", couple),
        show("couple fresh", lambda: couple(True)),
        show("health written back", health),
        show("health entered at the start", lambda: health(entered=True)),
        show("health, two homes, first set to 0", lambda: health(2, first=0)),
    ]))
