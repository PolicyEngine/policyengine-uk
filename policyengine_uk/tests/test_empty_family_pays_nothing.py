"""Only a family with a claimant can receive an award (WRA 2007 s.1,
SSCBA 1992 s.130). An empty family must not spoil another family's totals.
"""

import numpy as np
import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize(
    "year, region, ages, report",
    [
        (2015, "WALES", [30], 0.01),
        (2020, "SCOTLAND", [30, 35], 0.01),
        (2025, "LONDON", [30, 35], 0),
        (2025, "NORTHERN_IRELAND", [30], 0.01),
        (2026, "SCOTLAND", [30], 0),
        (2027, "WALES", [30, 35], 0),
    ],
)
@pytest.mark.parametrize("order", ["er", "re", "ere"])
def test_empty_family_awards(year, region, ages, report, order):
    people = {
        str(i): {"age": {year: age}, "esa_income_reported": {year: report}}
        for i, age in enumerate(ages)
    }
    families = {
        f"family{i}": {"members": list(people)} if kind == "r" else {}
        for i, kind in enumerate(order)
    }
    simulation = Simulation(
        situation={
            "people": people,
            "benunits": families,
            "household": {"members": list(people), "region": {year: region}},
        }
    )
    empty = np.array(list(order)) == "e"
    for name in (
        "esa_income",
        "income_support",
        "housing_benefit",
        "benefit_cap_reduction",
        "housing_benefit_benefit_cap_reduction",
        "universal_credit",
        "simulated_council_tax_reduction_benunit",
        "council_tax_reduction_non_dep_deductions",
        "legacy_benefits_home_letting_income",
        "uc_LHA_cap",
        "housing_benefit_LHA_rate",
    ):
        values = simulation.calculate(name, year)
        assert np.isfinite(values).all(), name
        assert values[empty] == pytest.approx(0, abs=0.01), name
    for name in ("household_benefits", "household_tax", "household_net_income"):
        assert np.isfinite(simulation.calculate(name, year)).all(), name
    if year == 2025 and ages == [30, 35]:
        # UC Regulations 2013 reg. 36, joint claimants, either aged 25+.
        assert simulation.calculate("universal_credit", year)[~empty] == pytest.approx(
            12 * 628.10, abs=0.01
        )


@pytest.mark.parametrize("order", ["er", "re"])
def test_an_empty_family_has_no_weight(order):
    families = {kind: {"members": ["someone"]} if kind == "r" else {} for kind in order}
    simulation = Simulation(
        situation={
            "people": {"someone": {"age": {2025: 40}}},
            "benunits": families,
            "households": {
                "home": {"members": ["someone"], "household_weight": {2025: 250}}
            },
        }
    )
    weights = simulation.calculate("benunit_weight", 2025)
    assert weights == pytest.approx([250 if kind == "r" else 0 for kind in order])


def test_empty_family_does_not_share_a_non_dependant_deduction():
    deduction = "household_benefits_individual_non_dep_deduction"
    simulation = Simulation(
        situation={
            "people": {
                "head": {"is_household_head": {2025: True}, deduction: {2025: 1}},
                "other": {deduction: {2025: 2}},
            },
            "benunits": {
                "tenant": {"members": ["head"]},
                "non_dependant": {"members": ["other"]},
                "empty": {},
            },
        }
    )
    # HB Regs 2006 reg. 74(1): the tenant's claim bears the other adult's
    # deduction, entered here as £2.
    assert simulation.calculate("housing_benefit_non_dep_deductions", 2025) == (
        pytest.approx([2, 0, 0], abs=0.01)
    )
