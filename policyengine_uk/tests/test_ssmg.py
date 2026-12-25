"""Synthetic reports of Sure Start Maternity Grants. Eligibility is given."""

import numpy as np
import pytest
from hypothesis import given, settings, strategies as st

from policyengine_uk import Simulation
from policyengine_uk.model_api import Scenario


def _situation(*reports):
    """Give each adult a separate household and benefit unit."""
    people, families, homes = {}, {}, {}
    for index, (country, cash) in enumerate(reports):
        name = f"person{index}"
        people[name] = {"age": {2026: 30}}
        if cash is not None:
            people[name]["ssmg_reported"] = {2026: cash}
        families[name] = {"members": [name]}
        homes[name] = {"members": [name]}
        if country is not None:
            homes[name]["country"] = {2026: country}
    return {"people": people, "benunits": families, "households": homes}


@pytest.mark.parametrize("rate", [500, 625, 0])
def test_rate_change_preserves_reported_grant_counts(rate):
    situation = _situation(
        ("ENGLAND", None),
        ("ENGLAND", 0),
        ("ENGLAND", -500),
        ("ENGLAND", 1),
        ("ENGLAND", 500),
        ("ENGLAND", 1_000),
        ("WALES", 1_500),
        ("NORTHERN_IRELAND", 1_000),
        ("ENGLAND", 1_250),
        ("UNKNOWN", 1_000),
        ("SCOTLAND", 1_000),
    )
    scenario = Scenario(parameter_changes={"gov.dwp.ssmg.rate": {"2026": rate}})
    sim = Simulation(situation=situation, scenario=scenario)
    counts = np.array([0, 0, 0, 1, 1, 2, 3, 2, 1, 1, 0])
    np.testing.assert_array_equal(sim.calculate("ssmg", 2026), counts * rate)


def test_default_location_does_not_establish_a_grant_count():
    sim = Simulation(situation=_situation((None, 1_000)))
    assert sim.calculate("ssmg", 2026)[0] == 500


def test_pooled_survey_reports_still_signal_receipt_only():
    sim = Simulation(situation=_situation(("ENGLAND", 1_000), ("SCOTLAND", 1_000)))
    # Exercise the data-source flag on synthetic inputs, without loading data.
    sim.built_from_dataset = True
    np.testing.assert_array_equal(sim.calculate("ssmg", 2026), [500, 0])


@settings(max_examples=12, deadline=None)
@given(grants=st.integers(1, 8), extra_pence=st.integers(1, 49_999))
def test_only_exact_awards_scale(grants, extra_pence):
    whole = grants * 500
    sim = Simulation(
        situation=_situation(
            ("ENGLAND", whole),
            ("ENGLAND", whole + extra_pence / 100),
            ("ENGLAND", whole - extra_pence / 100),
        )
    )
    np.testing.assert_array_equal(sim.calculate("ssmg", 2026), [whole, 500, 500])


def test_grants_enter_income_and_spending_once():
    situation = _situation(
        ("ENGLAND", 1_000), ("ENGLAND", 0), ("SCOTLAND", 1_000), ("SCOTLAND", 0)
    )
    for person in situation["people"].values():
        person["employment_income"] = {2026: 60_000}
    situation["benunits"]["person2"]["best_start_grant"] = {2026: 796.65}
    sim = Simulation(situation=situation)
    for variable in (
        "household_benefits",
        "household_net_income",
        "hbai_household_net_income",
        "gov_spending",
    ):
        english, english_control, scottish, scottish_control = sim.calculate(
            variable, 2026
        )
        assert english - english_control == pytest.approx(1_000, abs=0.01), variable
        assert scottish - scottish_control == pytest.approx(796.65, abs=0.01), variable
