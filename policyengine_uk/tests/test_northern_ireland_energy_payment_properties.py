"""Northern Ireland's £200 Energy Payment of March 2022 (SR 2022/28).

A person receiving income-related ESA, Income Support, income-based JSA,
Pension Credit or Universal Credit between 13 and 19 December 2021 got one
payment of £200. It doesn't count for those benefits (SR 2022/88).
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

PAYMENT = "northern_ireland_energy_payment"
QUALIFYING = [
    "esa_income",
    "income_support",
    "jsa_income",
    "pension_credit",
    "universal_credit",
]


def situation(year, units, homes=None):
    """Made-up families; homes gives each one's home, by default its own."""
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        members = []
        for j, age in enumerate(unit["ages"]):
            people[f"p{i}_{j}"] = {"age": {year: age}}
            members.append(f"p{i}_{j}")
        for name, value in unit.get("first", {}).items():
            people[members[0]][name] = {year: value}
        benunits[f"b{i}"] = {
            "members": members,
            "would_claim_uc": {year: unit.get("uc", True)},
            **{k: {year: v} for k, v in unit.get("awards", {}).items()},
        }
        home = f"h{homes[i] if homes else i}"
        households.setdefault(
            home,
            {
                "members": [],
                "region": {year: unit.get("region", "NORTHERN_IRELAND")},
                "tenure_type": {year: "OWNED_OUTRIGHT"},
            },
        )["members"] += members
    return {"people": people, "benunits": benunits, "households": households}


def test_who_gets_it_in_2021_22():
    units = [
        dict(ages=[40]),
        # A couple with children on one Universal Credit award.
        dict(ages=[40, 38, 5, 3]),
        dict(ages=[40], uc=False),
        dict(ages=[40], first={"employment_income": 40_000}),
        dict(ages=[40], region="WALES"),
        dict(ages=[40], region="SCOTLAND"),
        dict(ages=[40], region="LONDON"),
    ]
    simulation = Simulation(situation=situation(2021, units))
    np.testing.assert_array_equal(
        simulation.calculate(PAYMENT, 2021), [200, 200, 0, 0, 0, 0, 0]
    )


def test_each_qualifying_benefit():
    """Each benefit entered on its own, a penny of one, and none."""
    none = {name: 0 for name in QUALIFYING}
    units = [
        *[dict(ages=[40], awards={**none, name: 100}) for name in QUALIFYING],
        dict(ages=[40], awards={**none, "universal_credit": 0.01}),
        dict(ages=[40], awards=none),
    ]
    simulation = Simulation(situation=situation(2021, units))
    np.testing.assert_array_equal(
        simulation.calculate(PAYMENT, 2021), [200, 200, 200, 200, 200, 200, 0]
    )


def test_two_families_in_one_home_each_get_it():
    units = [dict(ages=[60]), dict(ages=[30]), dict(ages=[25], uc=False)]
    simulation = Simulation(situation=situation(2021, units, homes=[0, 0, 0]))
    np.testing.assert_array_equal(simulation.calculate(PAYMENT, 2021), [200, 200, 0])


def test_no_other_year():
    for year in (2015, 2020, 2022, 2025):
        simulation = Simulation(
            situation=situation(year, [dict(ages=[40]), dict(ages=[70])])
        )
        assert not simulation.calculate(PAYMENT, year).any()


def test_totals_rise_by_the_payment_and_benefits_do_not_change():
    reform = Reform.from_dict(
        {"gov.dfc.energy_payment.amount": {"2021": 0}}, country_id="uk"
    )
    inputs = situation(2021, [dict(ages=[40])])
    paid = Simulation(situation=inputs)
    unpaid = Simulation(situation=inputs, reform=reform)

    def change(name):
        return (
            paid.calculate(name, 2021, map_to="household")[0]
            - unpaid.calculate(name, 2021, map_to="household")[0]
        )

    for name in [
        "household_benefits",
        "gov_spending",
        "hbai_benefits",
        "household_net_income",
        "hbai_household_net_income",
        "pre_budget_change_household_benefits",
    ]:
        assert change(name) == pytest.approx(200, abs=0.01), name
    for name in QUALIFYING:
        assert change(name) == 0, name


@settings(
    max_examples=10,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(
    units=st.lists(
        st.fixed_dictionaries(
            {
                "ages": st.lists(st.integers(19, 90), min_size=1, max_size=2),
                "uc": st.booleans(),
                "region": st.sampled_from(["NORTHERN_IRELAND", "WALES"]),
                "first": st.fixed_dictionaries(
                    {
                        "employment_income": st.integers(-1_000, 40_000),
                        "income_support_reported": st.sampled_from([0, 3_000]),
                        "esa_income_reported": st.sampled_from([0, 4_000]),
                        "jsa_income_reported": st.sampled_from([0, 3_800]),
                    }
                ),
            }
        ),
        min_size=10,
        max_size=20,
    ),
    year=st.sampled_from([2021, 2021, 2022]),
)
def test_drawn_families(units, year):
    simulation = Simulation(situation=situation(year, units))
    on_benefit = sum(simulation.calculate(name, year) for name in QUALIFYING) > 0
    here = np.array([unit["region"] == "NORTHERN_IRELAND" for unit in units])
    np.testing.assert_array_equal(
        simulation.calculate(PAYMENT, year), 200 * (on_benefit & here & (year == 2021))
    )
