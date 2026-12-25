"""Throwaway: pairs of joined changes, against figures worked out by hand. Not for merging."""

import numpy as np
import pytest

from policyengine_uk import Simulation


def sim(people, families, home, year):
    dated = lambda facts: {k: v if k == "members" else {year: v} for k, v in facts.items()}
    return Simulation(
        situation={
            "people": {k: dated(v) for k, v in people.items()},
            "benunits": {k: dated(v) for k, v in families.items()},
            "households": {"home": dated(dict(home, members=list(people)))},
        }
    )


HOME = dict(local_authority="MAIDSTONE", tenure_type="RENT_FROM_COUNCIL")
SCOTTISH = dict(region="SCOTLAND", local_authority="GLASGOW_CITY", tenure_type="RENT_FROM_COUNCIL")


@pytest.mark.parametrize("rooms, factor", [(3, 1), (4, 0.86), (5, 0.75)])
def test_3642_with_3655(rooms, factor):
    """Two joint tenants pay 3,000 and 9,000, with one non-dependant: 20.40 a week by rent share."""
    s = sim(
        {
            "a": dict(age=40, is_household_head=True, is_liable_for_household_rent=True),
            "b": dict(age=40, is_liable_for_household_rent=True),
            "sam": dict(age=30, is_liable_for_household_rent=False),
        },
        {
            "fa": dict(members=["a"], benunit_rent=3000, housing_benefit_applicable_income=0),
            "fb": dict(members=["b"], benunit_rent=9000, housing_benefit_applicable_income=0),
            "fs": dict(members=["sam"], benunit_rent=0),
        },
        dict(HOME, rent=12000, num_bedrooms=rooms),
        2026,
    )
    np.testing.assert_allclose(s.calculate("housing_benefit_non_dep_deductions", 2026)[:2], [265.20, 795.60], atol=0.01)
    np.testing.assert_allclose(
        s.calculate("housing_benefit_entitlement", 2026)[:2], [3000 * factor - 265.20, 9000 * factor - 795.60], atol=0.01
    )


@pytest.mark.parametrize("rooms, foster, amount", [(1, False, 9600), (2, True, 9600), (3, True, 8256), (4, True, 7200)])
def test_3274_with_3655(rooms, foster, amount):
    """A foster carer and a placed child in a council home: one room for the carer, one for the child if there is one."""
    s = sim(
        {
            "carer": dict(age=40, is_household_head=True),
            "child": dict(age=5, is_child_or_young_person_placed_with_family=True),
        },
        {"f": dict(members=["carer", "child"], housing_benefit_applicable_income=0)},
        dict(HOME, rent=9600, num_bedrooms=rooms),
        2024,
    )
    assert s.calculate("is_housing_benefit_qualifying_parent_or_carer", 2024)[0] == foster
    assert s.calculate("housing_benefit_entitlement", 2024)[0] == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize("award, amount", [(0, 8256), (2990, 9600), (6000, 9600)])
def test_3490_with_3655(award, amount):
    """A mother and two boys in three bedrooms. Half a year or more of the highest care award gives the boy his own."""
    s = sim(
        {
            "mother": dict(age=40, is_household_head=True, cdp_care=0),
            "boy": dict(age=6, is_male=True, cdp_care=award, cdp_care_category="HIGHER" if award else "NONE",
                        cannot_reasonably_share_bedroom_due_to_disability=True),
            "brother": dict(age=8, is_male=True, cdp_care=0),
        },
        {"f": dict(members=["mother", "boy", "brother"], housing_benefit_applicable_income=0)},
        dict(SCOTTISH, rent=9600, num_bedrooms=3),
        2024,
    )
    assert s.calculate("housing_benefit_entitlement", 2024)[0] == pytest.approx(amount, abs=0.01)
    assert s.calculate("uc_housing_costs_element", 2024)[0] == pytest.approx(amount, abs=0.01)


@pytest.mark.parametrize("age, name", [(17.9, "UNDER_18"), (20.5, "BETWEEN_18_20"), (22.4, "BETWEEN_21_22"), (24.6, "BETWEEN_23_24"), (25, "OVER_24")])
def test_3529_with_3591(age, name):
    """The wage band and the hourly rate in the Universal Credit threshold are those of one age."""
    s = sim({"p": dict(age=age)}, {"f": dict(members=["p"])}, dict(HOME, rent=0), 2023)
    scale = s.tax_benefit_system.parameters(2023).gov.hmrc.minimum_wage.non_apprentice
    whole = scale.calc(np.array([np.floor(age)]))[0]
    from policyengine_uk.utils.uc_earnings_threshold import threshold_hourly_rate

    rate = threshold_hourly_rate(s.populations["person"], _period(2023), scale)
    print(age, str(s.calculate("minimum_wage_category", 2023)[0]), whole, rate)
    assert str(s.calculate("minimum_wage_category", 2023)[0]) == name
    assert rate[0] == whole


def _period(year):
    from policyengine_core.periods import period

    return period(year)
