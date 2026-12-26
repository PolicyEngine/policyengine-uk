"""Throwaway figures and times."""
import importlib.util
import time
from pathlib import Path
import numpy as np
import pytest
from policyengine_uk.tests import test_uc_carer_element_order as t
from policyengine_uk.utils import couple_carer_award as c

spec = importlib.util.spec_from_file_location("zz_reader_tools", Path(__file__).with_name("zz_reader_tools.py"))
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
E = t.EITHER
APP = {**E, "employment_income_before_lsr": 8_000, "hours_worked": 900, "qualifies_for_apprentice_minimum_wage": True}
LIM = {"uc_limited_capability_for_WRA": True}
P = lambda n, **k: {**t.PENSIONER, "private_pension_income": n, **k}
ROWS = {
    "worked": (t.family(t.WORKER, {}), "NORTH_WEST", 2026),
    "lcwra + 12000 worker": (t.family({**E, **LIM}, t.OVER_THE_LIMIT, 6), "NORTH_WEST", 2026),
    "same Scotland": (t.family({**E, **LIM}, t.OVER_THE_LIMIT, 6), "SCOTLAND", 2026),
    "outside claim + 12000 worker": (t.family({**E, "uc_is_ineligible_partner": True}, t.OVER_THE_LIMIT, 6), "NORTH_WEST", 2026),
    "outside claim, 5000": (t.family({"employment_income_before_lsr": 5_000}, {"uc_is_ineligible_partner": True}, 2, would_claim_carers_allowance=True), "NORTH_WEST", 2026),
    "apprentice claims, child 3": (t.family(APP, {}, 3), "NORTH_WEST", 2026),
    "apprentice claims, child 2": (t.family(APP, {}, 2), "NORTH_WEST", 2026),
    "apprentice both claim, head, child 3": (t.family({**APP, "is_benunit_head": True}, {"is_benunit_head": False}, 3, would_claim_carers_allowance=True), "NORTH_WEST", 2026),
    "lcwra reported": (t.family({**E, **LIM, "carers_allowance_reported": 4495.4}, t.OVER_THE_LIMIT, 6), "NORTH_WEST", 2026),
    **{f"P1 pension {n}": (t.couple(t.HEAD, P(n)), "NORTH_WEST", 2026) for n in (1000, 3000, 4000, 5000)},
    "P1 ESA 7500": (t.couple(t.HEAD, {**t.ON_ESA, "private_pension_income": 7500}), "NORTH_WEST", 2026),
    "P1 NI 2024": (t.couple(t.HEAD, {**t.ON_ESA, "esa_contrib": 6500, "private_pension_income": 7500}), "NORTHERN_IRELAND", 2024),
    "P1 Wales 2019": (t.couple({**t.HEAD, "age": 55}, {**t.ON_ESA, "age": 64, "esa_contrib": 5000, "private_pension_income": 6000}), "WALES", 2019),
    "P2 NI 2030": (t.couple({"employment_income_before_lsr": 9000}, {"esa_contrib": 4500}, age=35), "NORTHERN_IRELAND", 2030),
    "P3 Scotland": (t.couple(t.HEAD, {**t.PENSIONER, "state_pension": 9000}), "SCOTLAND", 2026),
}
V = [t.NET, "universal_credit", "uc_carer_element", t.HOURS, "household_tax", "scottish_carer_supplement"]


def test_figures():
    out = []
    for name, (people, region, year) in ROWS.items():
        pair = list(people.values())
        homes = [(pair, {"region": region}), ([pair[1], pair[0], *pair[2:]], {"region": region})]
        for which in ("main", "here"):
            sim = t.simulated(homes, year)
            with T.rules(sim, which):
                out.append(f"{name} | {which} | " + " ".join(f"{v[:9]}={np.asarray(sim.calculate(v, year, map_to='household')).round(2).tolist()}" for v in V))
    pytest.fail("\n".join(out), pytrace=False)


def test_times():
    out = []
    t.simulated(t.drawn_couples(5, 5), 2026).calculate(t.NET, 2026)
    for year in (2026, 2018):
        for number in (600, 30):
            for ask in (t.NET, "marginal_tax_rate")[: 2 if year == 2026 and number == 600 else 1]:
                for which in ("main", "here", "main", "here")[: 2 if ask != t.NET else 4]:
                    b = time.time()
                    sim = t.simulated(t.drawn_couples(3, number), year)
                    d = time.time()
                    with T.rules(sim, which):
                        sim.calculate(ask, year)
                    out.append(f"{year} {number} {ask} {which}: build {d - b:.2f} ask {time.time() - d:.2f}")
    pytest.fail("\n".join(out), pytrace=False)
