"""Throwaway check: Pension Credit additions, hand-worked, several families."""

import numpy as np
import pytest

from policyengine_uk import CountryTaxBenefitSystem, Simulation

SEVERE = {2018: 64.30, 2019: 65.85, 2026: 86.05}
CARER = {2018: 36.00, 2019: 36.85, 2026: 48.15}
FIRST = {2018: 0, 2019: 63.84, 2026: 81.07}
LIST = "gov.dwp.pension_credit.guarantee_credit.additions"


def simulation(year, country, reform=None):
    people = {
        "disabled": {"age": 80, "attendance_allowance": 100},
        "carer": {"age": 70, "carers_allowance_reported": 1},
        "grandparent": {"age": 75, "is_parent": True},
        "child": {"age": year - 2010},
        "plain": {"age": 70},
        "zero": {"age": 70, "attendance_allowance": 0, "carers_allowance_reported": 0},
    }
    units = {
        "a": ["disabled"],
        "b": ["carer"],
        "c": ["grandparent", "child"],
        "d": ["plain"],
        "e": ["zero"],
    }
    situation = {
        "people": {p: {k: {year: v} for k, v in d.items()} for p, d in people.items()},
        "benunits": {k: {"members": m} for k, m in units.items()},
        "households": {
            k: {"members": m, "country": {year: country}} for k, m in units.items()
        },
    }
    return Simulation(situation=situation, reform=reform)


@pytest.mark.parametrize("country", ["ENGLAND", "WALES", "NORTHERN_IRELAND"])
@pytest.mark.parametrize("year", [2018, 2019, 2026])
def test_additions(year, country):
    got = simulation(year, country).calculate("additional_minimum_guarantee", year)
    want = np.array([SEVERE[year], CARER[year], FIRST[year], 0, 0]) * 52
    np.testing.assert_allclose(np.asarray(got), want, atol=0.02)


def test_a_reform_of_the_list():
    reform = {LIST: {"2026-01-01.2026-12-31": ["carer_minimum_guarantee_addition"]}}
    got = simulation(2026, "ENGLAND", reform).calculate(
        "additional_minimum_guarantee", 2026
    )
    np.testing.assert_allclose(np.asarray(got), [0, 48.15 * 52, 0, 0, 0], atol=0.02)


def test_the_node_loads():
    node = CountryTaxBenefitSystem().parameters.get_child(LIST)
    assert len(node("2002-01-01")) == 3 and node.metadata["unit"] == "currency-GBP"
