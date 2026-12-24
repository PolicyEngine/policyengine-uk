import pytest
from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario


def sim(year, scenario=None, trace=False, **bu):
    s = Simulation(
        situation={
            "people": {"c": {"age": {year: 40}}},
            "benunits": {"b": {"members": ["c"], "would_claim_uc": {year: True}, "support_for_mortgage_interest_loan_capital": {year: 200_000}, **{k: {year: v} for k, v in bu.items()}}},
            "households": {"h": {"members": ["c"], "tenure_type": {year: "OWNED_WITH_MORTGAGE"}}},
        },
        scenario=scenario,
        trace=trace,
    )
    return s.calculate("support_for_mortgage_interest_loan", year).item()


def test_all():
    p = "gov.dwp.support_for_mortgage_interest.standard_interest_rate"
    got = {
        "reform": sim(2026, Scenario(parameter_changes={p: {"2026": 0.05}})),
        "trace": sim(2024, trace=True),
        **{y: sim(y) for y in (2010, 2014, 2015, 2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025, 2030)},
        **{f"new{y}": sim(y, support_for_mortgage_interest_months_on_benefit=0) for y in (2018, 2021, 2023, 2024, 2026)},
    }
    assert got == {}
