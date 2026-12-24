"""Lone Pensioner Allowance and Disabled Person's Allowance on Northern
Ireland's domestic rates.

SR 2008/124 regs. 3 and 8: 20% off the rates of someone aged 70 or over who
lives alone, ignoring the residents in the Schedule. Rates (NI) Order 1977
art. 31A(10): the rates on 25% of the capital value of an adapted home.

By hand on a bill of 1,200: Lone Pensioner Allowance 240, leaving 960;
Disabled Person's Allowance 300, leaving 900; both, 660, because regulation 8
doesn't take the 20% after Disabled Person's Allowance.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

RATE = "gov.local_authorities.domestic_rates.lone_pensioner_allowance.rate"
AGE = "gov.local_authorities.domestic_rates.lone_pensioner_allowance.minimum_age"


def situation(year, homes):
    """Made-up homes: families is a list of lists of ages, one per benefit
    unit; ignored lists the residents, by position, supplied as disregarded."""
    people, benunits, households = {}, {}, {}
    for i, home in enumerate(homes):
        members = []
        for k, ages in enumerate(home["families"]):
            names = [f"p{i}_{k}_{j}" for j in range(len(ages))]
            for name, age in zip(names, ages):
                people[name] = {"age": {year: age}}
                people[name]["has_other_lone_pensioner_allowance_disregard"] = {
                    year: len(members) in home.get("ignored", [])
                }
                members.append(name)
            benunits[f"b{i}_{k}"] = {"members": names}
        households[f"h{i}"] = {
            "members": members,
            "region": {year: home.get("region", "NORTHERN_IRELAND")},
            "tenure_type": {year: "OWNED_OUTRIGHT"},
            "domestic_rates": {year: home.get("bill", 1_200)},
            "qualifies_for_domestic_rates_disabled_persons_allowance": {
                year: home.get("adapted", False)
            },
            "would_claim_lone_pensioner_allowance": {year: home.get("claims", True)},
        }
    return {"people": people, "benunits": benunits, "households": households}


CASES = [
    (dict(families=[[75]]), 960),
    (dict(families=[[70]]), 960),
    (dict(families=[[69]]), 1_200),
    (dict(families=[[75, 74]]), 1_200),
    (dict(families=[[75], [40]]), 1_200),
    # Paragraph 6 ignores under-18s, and a carer once supplied.
    (dict(families=[[75, 17]]), 960),
    (dict(families=[[75], [18]]), 1_200),
    (dict(families=[[75], [40]], ignored=[1]), 960),
    # A pensioner who is in a listed description themselves still qualifies.
    (dict(families=[[75]], ignored=[0]), 960),
    # Ignoring the pensioner doesn't help another resident under 70.
    (dict(families=[[75], [40]], ignored=[0]), 1_200),
    # Two pensioners who are both ignored get one allowance, not two.
    (dict(families=[[75], [80]], ignored=[0, 1]), 960),
    (dict(families=[[75]], claims=False), 1_200),
    (dict(families=[[40]], adapted=True), 900),
    (dict(families=[[75]], adapted=True), 660),
    (dict(families=[[75]], bill=0), 0),
    (dict(families=[[75]], bill=-100, adapted=True), -100),
    *[
        (dict(families=[[75]], region=region, bill=1_200, adapted=True), 1_200)
        for region in ("LONDON", "WALES", "SCOTLAND")
    ],
]


@pytest.mark.parametrize("year", [2015, 2020, 2025, 2027])
def test_bill_after_reliefs(year):
    simulation = Simulation(situation=situation(year, [home for home, _ in CASES]))
    np.testing.assert_allclose(
        simulation.calculate("domestic_rates_less_reliefs", year),
        [expected for _, expected in CASES],
        atol=0.01,
    )


def test_totals_and_net_income_use_the_bill_after_reliefs():
    homes = [
        dict(families=[[75]]),
        dict(families=[[75]], claims=False),
        dict(families=[[75]], bill=0),
    ]
    simulation = Simulation(situation=situation(2025, homes))
    for name in ["household_tax", "gov_tax", "pre_budget_change_household_tax"]:
        tax = simulation.calculate(name, 2025)
        assert tax[0] - tax[2] == pytest.approx(960, abs=0.01), name
        assert tax[1] - tax[2] == pytest.approx(1_200, abs=0.01), name
    for name in ["household_net_income", "hbai_household_net_income"]:
        income = simulation.calculate(name, 2025)
        assert income[0] - income[1] == pytest.approx(240, abs=0.01), name


def test_reform_changes_the_rate_and_the_age():
    reform = Reform.from_dict({RATE: {"2025": 0.5}, AGE: {"2025": 66}}, country_id="uk")
    homes = [dict(families=[[66]]), dict(families=[[65]])]
    simulation = Simulation(situation=situation(2025, homes), reform=reform)
    np.testing.assert_allclose(
        simulation.calculate("domestic_rates_less_reliefs", 2025), [600, 1_200]
    )


HOMES = st.fixed_dictionaries(
    {
        "families": st.lists(
            st.lists(st.integers(18, 95), min_size=1, max_size=2).flatmap(
                lambda adults: st.lists(st.integers(0, 17), max_size=2).map(
                    lambda children: adults + children
                )
            ),
            min_size=1,
            max_size=3,
        ),
        "ignored": st.lists(st.integers(0, 5), max_size=3),
        "bill": st.sampled_from([0, 0.01, 999.99, 1_200, 5_000]),
        "adapted": st.booleans(),
        "claims": st.booleans(),
        "region": st.sampled_from(["NORTHERN_IRELAND", "NORTHERN_IRELAND", "WALES"]),
    }
)


@settings(
    max_examples=12,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(homes=st.lists(HOMES, min_size=10, max_size=20), year=st.integers(2015, 2027))
def test_drawn_homes_match_the_regulations(homes, year):
    """Compare with the rule written out resident by resident. No drawn adult
    is a Child Benefit young person unless the model says so."""
    simulation = Simulation(situation=situation(year, homes))
    child_benefit = simulation.calculate("is_child_benefit_payable_for_person", year)
    actual = simulation.calculate("domestic_rates_less_reliefs", year)
    start = 0
    for home, result in zip(homes, actual):
        ages = [age for family in home["families"] for age in family]
        payable = child_benefit[start : start + len(ages)]
        start += len(ages)
        ignored = [
            age < 18 or i in home["ignored"] or bool(payable[i])
            for i, age in enumerate(ages)
        ]
        alone = any(
            age >= 70 and all(ignored[k] for k in range(len(ages)) if k != i)
            for i, age in enumerate(ages)
        )
        share = 1.0
        if home["region"] == "NORTHERN_IRELAND":
            share -= 0.2 * (alone and home["claims"]) + 0.25 * home["adapted"]
        assert result == pytest.approx(home["bill"] * share, abs=0.01)
