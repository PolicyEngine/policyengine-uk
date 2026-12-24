"""Throwaway: households worked by hand."""

import copy
import importlib.util
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.programs import budget_programs
from policyengine_uk.variables.household.income.hbai_household_net_income import (
    HBAI_HOUSEHOLD_NET_INCOME_ADDS as ADDS,
    HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS as SUBS,
)

NEW = "basic_income" in ADDS
RAW = "hbai_household_net_income_before_reset_to_zero"
HBAI = "hbai_household_net_income"
SIX = ["parents_learning_allowance", "adult_dependants_grant", "travel_grant",
       "bursary_fund_16_to_19", "basic_income", "disability_basic_income"]
BI = "gov.contrib.ubi_center.basic_income."
UP = "gov.contrib.benefit_uprating."


def sit(homes, year, nations="ENGLAND", claims=False):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, people in enumerate(homes):
        names = []
        for j, person in enumerate(people):
            names.append(f"p{i}_{j}")
            s["people"][names[-1]] = {k: {year: v} for k, v in person.items()}
        s["benunits"][f"b{i}"] = {"members": names, "would_claim_uc": {year: claims},
                                  "claims_all_entitled_benefits": {year: claims}}
        n = nations if isinstance(nations, str) else nations[i % len(nations)]
        s["households"][f"h{i}"] = {"members": names, "country": {year: n},
                                    "council_tax": {year: 0}, "household_energy_payment": {year: 0},
                                    "household_weight": {year: 1}}
    return s


def hh(sim, v, year):
    return np.array(sim.calculate(v, year, map_to="household"), dtype=np.float64)


LINES = []


def say(*a):
    LINES.append(" ".join(map(str, a)))


@pytest.fixture(autouse=True)
def show():
    LINES.clear()
    yield
    if LINES:
        pytest.fail("\n".join(LINES), pytrace=True)


STUDENT = dict(age=30, in_HE=True, is_parent=True)


def test_reviewer_parent_and_the_floor():
    homes = [[dict(STUDENT, maintenance_expenses=m), dict(age=3)] for m in (6_500, 3_378.60, 3_000, 1_000)]
    sim = Simulation(situation=sit(homes, 2025))
    say("PARENT raw", hh(sim, RAW, 2025), "hbai", hh(sim, HBAI, 2025))
    if NEW:
        np.testing.assert_allclose(hh(sim, RAW, 2025), [-3_121.40, 0, 378.60, 2_378.60], atol=0.01)
        np.testing.assert_allclose(hh(sim, HBAI, 2025), [0, 0, 378.60, 2_378.60], atol=0.01)
    else:
        np.testing.assert_allclose(hh(sim, RAW, 2025), [-5_145.40, -2_024, -1_645.40, 354.60], atol=0.01)


def test_reviewer_responses():
    s = sit([[dict(age=40, employment_income=5_000, pip_dl_category="STANDARD")]], 2025)
    for reform in ({BI + "amount.flat": 100}, {UP + "all": 0.1}):
        sim = Simulation(situation=s, reform=reform)
        say("REVIEWER", reform, hh(sim, HBAI, 2025), sim.calculate("relative_income_change", 2025),
              sim.calculate("marginal_tax_rate", 2025))


NATIONS = ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]


def drawn(year, seed):
    rng = np.random.default_rng(seed)
    homes = []
    for i in range(48):
        a = dict(age=int(rng.integers(18, 85)), employment_income=float(rng.choice([0, 0, 7_000, 16_000, 45_000])),
                 maintenance_expenses=float(rng.choice([0, 0, 9_000])))
        if rng.random() < 0.4:
            a["pip_dl_category"] = "ENHANCED"
        if a["age"] >= 67:
            a["state_pension_reported"] = float(rng.choice([0, 6_000, 12_000]))
        if rng.random() < 0.5:
            a[SIX[int(rng.integers(4))]] = float(rng.choice([0, 0.01, 500, 3_545]))
        home = [a]
        if rng.random() < 0.4:
            home.append(dict(age=int(rng.integers(18, 80))))
        if rng.random() < 0.5:
            home.append(dict(age=int(rng.integers(0, 16))))
        homes.append(home)
    return sit(homes, year, NATIONS, claims=True)


@pytest.mark.parametrize("year", [2015, 2019, 2021, 2023, 2025, 2026, 2030])
def test_current_law_to_the_bit_and_reforms(year):
    if not NEW:
        pytest.skip("new only")
    s = drawn(year, year)
    now = Simulation(situation=s)
    f32 = lambda sim, names: sum(np.asarray(sim.calculate(v, year, map_to="household"), dtype=np.float32) for v in names)
    old = f32(now, [a for a in ADDS if a not in SIX]) - f32(now, SUBS)
    grants = sum(hh(now, g, year) for g in SIX)
    raw = hh(now, RAW, year)
    none = grants == 0
    assert none.sum() > 10
    say(year, "largest gap with no grant", np.abs(raw - old)[none].max())
    np.testing.assert_allclose(raw[none], old[none], atol=0.005)
    np.testing.assert_allclose(raw, old + grants, atol=0.02)
    # What each rate covers, written out: not from the helper.
    kinds = {t.variable for t in budget_programs() if t.budget == "benefit"}
    general = [a for a in ADDS if a in kinds and a not in ("basic_income", "tax_credit_covid_support_payment")]
    for no_ct in (False, True):
        for r_all, r_non in ((0.1, 0), (0, 0.07), (0.05, -0.02), (-1, 0)):
            reform = {UP + "all": {str(year): r_all}, UP + "non_sp": {str(year): r_non},
                      BI + "amount.flat": {str(year): 50}, "gov.contrib.abolish_council_tax": {str(year): no_ct}}
            sim = Simulation(situation=s, reform=reform)
            g = [a for a in general if not (no_ct and a == "council_tax_benefit")]
            adds = [a for a in ADDS if not (no_ct and a == "council_tax_benefit")]
            subs = [a for a in SUBS if not (no_ct and a in ("council_tax", "scottish_high_value_council_tax"))]
            want = sum(hh(sim, a, year) for a in adds) - sum(hh(sim, a, year) for a in subs)
            want = want + r_all * sum(hh(sim, a, year) for a in g)
            want = want + r_non * sum(hh(sim, a, year) for a in g if a != "state_pension")
            np.testing.assert_allclose(hh(sim, RAW, year), want, atol=0.03)
            np.testing.assert_allclose(hh(sim, HBAI, year), np.maximum(want, 0), atol=0.03)


def test_basic_income_phase_out_and_child_benefit_withdrawal():
    s = sit([[dict(age=40, employment_income=10_000)], [dict(age=40), dict(age=3)]], 2025)
    base = {BI + "amount.flat": 100}
    out = Simulation(situation=s, reform={**base, BI + "phase_out.individual.rate": 0.2, BI + "phase_out.individual.threshold": 5_000})
    say("PHASE OUT", hh(out, "basic_income", 2025), hh(out, HBAI, 2025))
    if NEW:
        # 5,200 - 0.2 x 5,000 = 4,200.
        assert hh(out, HBAI, 2025)[0] == pytest.approx(14_200, abs=0.01)
    cb = Simulation(situation=s, reform={**base, BI + "interactions.withdraw_cb": True})
    say("WITHDRAW CB", hh(cb, "child_benefit", 2025), hh(cb, HBAI, 2025))


def test_partner_near_the_grant_limit_in_apply_dynamics():
    from policyengine_uk.dynamics.progression import calculate_derivative

    couple = lambda pay: [dict(age=45, employment_income=pay, gender="MALE", employment_status="FT_EMPLOYED", hours_worked=1_900),
                          dict(STUDENT, gender="FEMALE", employment_status="STUDENT"), dict(age=8)]
    cut = {"gov.hmrc.national_insurance.class_1.rates.employee.main": {"2025": 0.06}}
    for pay in (15_000, 16_500, 21_000, 25_000):
        s = sit([couple(pay)], 2025)
        base = Microsimulation(situation=s)
        got = {g: float(hh(base, g, 2025)[0]) for g in SIX[:2]}
        got["income"] = float(np.array(base.calculate("parents_learning_allowance_household_income", 2025))[1])
        rate = float(calculate_derivative(base, year=2025).iloc[0])
        net = float(calculate_derivative(base, target_variable="household_net_income", year=2025).iloc[0])
        sim = Microsimulation(situation=s, scenario=Scenario(parameter_changes=cut))
        d = sim.apply_dynamics(2025).progression
        say("PARTNER", pay, got, "keeps", rate, "of a pound; household_net_income", net,
              "pay moves", round(float(d["total_response"].iloc[0]), 2), "substitution", round(float(d["substitution_response"].iloc[0]), 2))


def test_a_cliff_that_main_has():
    # Free school meals end at £7,400 of earnings for a Universal Credit family in 2025.
    home = [dict(age=35, employment_income=7_000, gender="FEMALE", employment_status="PT_EMPLOYED", hours_worked=700)] + [dict(age=a) for a in (6, 8, 10, 12)]
    from policyengine_uk.dynamics.progression import calculate_derivative
    carer = [dict(age=40, employment_income=10_000, private_pension_income=6_000, care_hours=40, carers_allowance_reported=4_331.60,
                  gender="MALE", employment_status="PT_EMPLOYED", hours_worked=900)]
    s = sit([home, carer], 2025, claims=True)
    base = Microsimulation(situation=s)
    say("CLIFF meals", hh(base, "free_school_meals", 2025), "carers", hh(base, "carers_allowance", 2025),
          "keeps", calculate_derivative(base, year=2025).tolist())


def test_scottish_new_issue():
    s = sit([[dict(age=30), dict(age=6, dla_sc_category="HIGHER")]], 2026, "SCOTLAND")
    sim = Simulation(situation=s)
    say("CWHP", {v: hh(sim, v, 2026) for v in ("child_winter_heating_payment", "household_benefits", HBAI, "child_disability_payment", "dla")})


def load():
    path = Path(__file__).parent / "code_health/test_hbai_income_lists.py"
    spec = importlib.util.spec_from_file_location("lists_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_one_payment_change_to_any_lists_fails():
    if not NEW:
        pytest.skip("new only")
    m = load()
    real = {k: list(v) for k, v in m.LISTS.items()}

    def passes():
        try:
            for name in m.LISTS:
                m.test_each_list_holds_exactly_the_payments_named_for_it(name)
                m.test_no_list_counts_a_payment_twice(name)
        except AssertionError:
            return False
        return True

    assert passes()
    names = set().union(*map(set, real.values())) | {"student_payments", "student_loans", "council_tax", "cold_weather_payment"}
    tried = missed = 0
    for mask in range(1, 8):
        chosen = [k for i, k in enumerate(real) if mask >> i & 1]
        for payment in names:
            for act in ("add", "drop"):
                m.LISTS.update(copy.deepcopy(real))
                changed = False
                for k in chosen:
                    if act == "add":
                        m.LISTS[k].append(payment); changed = True
                    elif payment in m.LISTS[k]:
                        m.LISTS[k].remove(payment); changed = True
                if changed:
                    tried += 1
                    missed += passes()
    m.LISTS.update(real)
    say("changes tried", tried, "missed", missed)
    assert missed == 0
