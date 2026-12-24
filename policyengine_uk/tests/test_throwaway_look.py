"""Throwaway: the draft's statements on who moves, worked by hand."""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Microsimulation, Simulation
from policyengine_uk.model_api import Scenario
from policyengine_uk.variables.household.income.hbai_household_net_income import (
    HBAI_HOUSEHOLD_NET_INCOME_ADDS as ADDS,
    HBAI_HOUSEHOLD_NET_INCOME_SUBTRACTS as SUBTRACTS,
)

NEW = "basic_income" in ADDS
GRANTS = [
    "parents_learning_allowance",
    "adult_dependants_grant",
    "travel_grant",
    "bursary_fund_16_to_19",
]
RAW = "hbai_household_net_income_before_reset_to_zero"
HBAI = "hbai_household_net_income"
UBI = {"gov.contrib.ubi_center.basic_income.amount.flat": {"2025": 100}}
UP = {"gov.contrib.benefit_uprating.all": {"2025": 0.1}}


def situation(homes, year, country="ENGLAND"):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, people in enumerate(homes):
        names = []
        for j, person in enumerate(people):
            person = dict(person)
            names.append(f"p{i}_{j}")
            s["people"][names[-1]] = {k: {year: v} for k, v in person.items()}
        s["benunits"][f"b{i}"] = {
            "members": names,
            "would_claim_uc": {year: False},
            "claims_all_entitled_benefits": {year: False},
        }
        s["households"][f"h{i}"] = {
            "members": names,
            "country": {year: country},
            "council_tax": {year: 0},
            "household_energy_payment": {year: 0},
            "household_weight": {year: 1},
        }
    return s


def workers(*pay, grants=None):
    grants = grants or {}
    return [
        [dict(age=40, employment_income=p, **grants.get(i, {}))]
        for i, p in enumerate(pay)
    ]


def calc(sim, variable, year=2025):
    return np.array(sim.calculate(variable, year), dtype=float)


@pytest.mark.parametrize("year", range(2015, 2031))
def test_nobody_falls_and_only_the_grants_move_income(year):
    rng = np.random.default_rng(year)
    homes = []
    for i in range(60):
        adult = dict(
            age=int(rng.integers(18, 80)),
            employment_income=float(rng.choice([0, 6_000, 14_000, 40_000])),
            maintenance_expenses=float(rng.choice([0, 0, 7_000])),
        )
        if rng.random() < 0.5:
            adult[GRANTS[int(rng.integers(4))]] = float(rng.integers(100, 3_000))
        home = [adult]
        if rng.random() < 0.4:
            home.append(dict(age=int(rng.integers(0, 15))))
        homes.append(home)
    sim = Simulation(situation=situation(homes, year))
    entries = [a for a in ADDS if a not in [*GRANTS, "basic_income", "disability_basic_income"]]
    before = sum(np.array(sim.calculate(a, year, map_to="household"), dtype=float) for a in entries)
    before = before - sum(np.array(sim.calculate(a, year, map_to="household"), dtype=float) for a in SUBTRACTS)
    grants = sum(np.array(sim.calculate(a, year, map_to="household"), dtype=float) for a in GRANTS)
    assert (grants > 0).sum() > 10
    raw, final = calc(sim, RAW, year), calc(sim, HBAI, year)
    np.testing.assert_allclose(raw, before + grants * NEW, atol=0.05)
    np.testing.assert_allclose(final, np.maximum(0, raw), atol=0.01)
    assert (final >= np.maximum(0, before) - 0.05).all()
    floor = (before + grants <= 0) & (grants > 0)
    print(year, "absorbed by the floor", floor.sum())
    assert floor.any()
    for v in ("basic_income", "disability_basic_income", "two_child_limit_payment",
              "scottish_benefit_cap_mitigation", "scottish_young_parent_top_up"):
        assert (calc(sim, v, year) == 0).all()


@pytest.mark.parametrize("year", range(2015, 2031))
@pytest.mark.parametrize("country", ["ENGLAND", "SCOTLAND", "WALES", "NORTHERN_IRELAND"])
def test_who_gets_the_grants(year, country):
    homes = [
        [dict(age=30, in_HE=True, is_parent=True), dict(age=3)],
        [dict(age=30, is_parent=True), dict(age=3)],
        [dict(age=19, is_parent=True), dict(age=1)],
        [dict(age=30, in_HE=True), dict(age=30)],
        [dict(age=19), dict(age=19)],
        [dict(age=22, in_HE=True, travel_grant_abroad_placement=True, travel_grant_eligible_expenses=1_000)],
        [dict(age=22, in_HE=True, travel_grant_abroad_placement=True)],
        [dict(age=17, bursary_fund_16_to_19_in_qualifying_education=True,
              bursary_fund_16_to_19_in_care_or_care_leaver=True,
              bursary_fund_16_to_19_participation_costs=5_000)],
        [dict(age=17, bursary_fund_16_to_19_in_qualifying_education=True,
              bursary_fund_16_to_19_in_care_or_care_leaver=True)],
    ]
    sim = Simulation(situation=situation(homes, year, country))
    got = {g: np.array(sim.calculate(g, year, map_to="household")).round(2).tolist() for g in GRANTS}
    print(year, country, got)
    e = country == "ENGLAND"
    assert got["parents_learning_allowance"] == [2_024 * e, 0, 0, 0, 0, 0, 0, 0, 0]
    assert got["adult_dependants_grant"] == [0, 0, 0, 3_545 * e, 0, 0, 0, 0, 0]
    assert got["travel_grant"][:5] == [0] * 5 and got["travel_grant"][6:] == [0] * 3
    assert (got["travel_grant"][5] > 0) == e
    assert got["bursary_fund_16_to_19"] == [0] * 7 + [1_200 * e, 0]


def test_the_grants_scottish_child_payment_and_uprating_rates_under_current_law():
    p = CountryTaxBenefitSystem().parameters
    for year in range(2015, 2031):
        c = p(f"{year}-06-01").gov.contrib
        assert c.benefit_uprating.all == 0 and c.benefit_uprating.non_sp == 0
        print(year, p(f"{year}-06-01").gov.dfe.travel_grant.initial_contribution)


def test_the_poverty_line_can_rise_past_a_household():
    # All live alone. Median 8,000: line 4,800, so 5,000 is above it. With a
    # £600 grant the median person has 8,600: line 5,160.
    pay = (4_000, 5_000, 8_000, 9_000, 10_000)
    grant = {2: dict(travel_grant=600)}
    before = Microsimulation(situation=situation(workers(*pay), 2025))
    after = Microsimulation(situation=situation(workers(*pay, grants=grant), 2025))
    assert calc(before, "in_relative_poverty_bhc").tolist() == [1, 0, 0, 0, 0]
    assert calc(after, "in_relative_poverty_bhc").tolist() == [1, int(NEW), 0, 0, 0]
    # A £1,500 grant takes the third past the fourth.
    more = Microsimulation(situation=situation(workers(*pay, grants={2: dict(travel_grant=1_500)}), 2025))
    print(calc(before, "household_income_decile"), calc(more, "household_income_decile"))
    assert calc(before, "household_income_decile").tolist() == [2, 4, 6, 8, 10]
    assert calc(more, "household_income_decile").tolist() == ([2, 4, 8, 6, 10] if NEW else [2, 4, 6, 8, 10])


def test_a_grant_can_lift_a_student_out_of_poverty():
    pay = (4_000, 5_000, 8_000, 9_000, 10_000)
    sim = Microsimulation(situation=situation(workers(*pay, grants={0: dict(travel_grant=1_000)}), 2025))
    assert calc(sim, "in_relative_poverty_bhc").tolist() == [int(not NEW), 0, 0, 0, 0]


def test_basic_income_reaches_poverty_and_deciles():
    # 4,000 against a line of 5,400. With £5,200 each: 9,200 against 8,520.
    s = situation(workers(4_000, 8_000, 9_000, 10_000, 11_000), 2025)
    sim = Microsimulation(situation=s, scenario=Scenario(parameter_changes=UBI))
    assert calc(sim, "basic_income").tolist() == [5_200] * 5
    assert calc(sim, "in_relative_poverty_bhc").tolist() == [int(not NEW), 0, 0, 0, 0]


CLAIMANT = [[dict(age=40, employment_income=5_000, pip_dl_category="STANDARD", hours_worked=1_000, gender="MALE", employment_status="PT_EMPLOYED")]]


def test_uprating_reaches_income_and_moves_a_decile():
    # 73.90 x 52 = 3,842.80, and a tenth of it 384.28: 8,842.80 to 9,227.08.
    s = situation(CLAIMANT + workers(9_000, 4_000, 5_000, 12_000), 2025)
    now, then = (Microsimulation(situation=s, scenario=Scenario(parameter_changes=c)) for c in ({}, UP))
    assert calc(now, HBAI)[0] == pytest.approx(8_842.80, abs=0.01)
    assert calc(then, HBAI)[0] == pytest.approx(8_842.80 + 384.28 * NEW, abs=0.01)
    assert calc(then, "household_benefits")[0] == pytest.approx(3_842.80 * 1.1, abs=0.01)
    print(calc(now, "household_income_decile"), calc(then, "household_income_decile"))
    assert calc(now, "household_income_decile").tolist() == [6, 8, 2, 4, 10]
    assert calc(then, "household_income_decile").tolist() == ([8, 6, 2, 4, 10] if NEW else [6, 8, 2, 4, 10])


def test_a_grant_is_in_the_base_of_the_relative_change():
    from policyengine_uk.dynamics.progression import calculate_relative_income_change

    home = [[dict(CLAIMANT[0][0], travel_grant=600)]]
    sim = Microsimulation(situation=situation(home, 2025), scenario=Scenario(parameter_changes=UBI))
    rel = calculate_relative_income_change(sim, year=2025)["rel_change"].iloc[0]
    assert rel == pytest.approx(NEW * 5_200 / 9_442.80, abs=1e-5)


@pytest.mark.parametrize("change, paid", [(UBI, 5_200), (UP, 384.28)])
def test_labour_supply(change, paid):
    from policyengine_uk.dynamics.progression import calculate_relative_income_change

    build = lambda: Microsimulation(situation=situation(CLAIMANT, 2025), scenario=Scenario(parameter_changes=change))
    rel = calculate_relative_income_change(build(), year=2025)["rel_change"].iloc[0]
    assert rel == pytest.approx(NEW * paid / 8_842.80, abs=1e-5)
    # A single man: income elasticity -0.05, and no change in his marginal rate.
    sim = build()
    sim.apply_dynamics(2025)
    pay = float(calc(sim, "employment_income")[0])
    print("pay after dynamics", pay)
    assert pay == pytest.approx(5_000 - 0.05 * 5_000 * NEW * paid / 8_842.80, abs=0.02)
    # The responses set by a reform's elasticities read household_net_income.
    s = Simulation(situation=situation(CLAIMANT, 2025), reform=change)
    print("relative_income_change", calc(s, "relative_income_change"), calc(s, "marginal_tax_rate"))
    net = calc(s, "household_net_income")[0]
    assert calc(s, "relative_income_change")[0] == pytest.approx(paid / (net - paid), abs=1e-4)
    base = Simulation(situation=situation(CLAIMANT, 2025))
    assert calc(s, "marginal_tax_rate").tolist() == calc(base, "marginal_tax_rate").tolist()
