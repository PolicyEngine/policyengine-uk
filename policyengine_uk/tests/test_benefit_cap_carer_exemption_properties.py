"""Carers and the benefit cap before 7 November 2016.

Great Britain: HB Regs 2006 regs 75F and 75G and UC Regs 2013 regs 79(4) and
83, as first in force, count Carer's Allowance and exempt no carer. Northern
Ireland: SR 2006/405 regs 73F(1)(h) and 73G exempt carers from the start.

By hand for a lone parent of five on Carer's Allowance in 2015-16, with
council rent of 9,000: Carer's Allowance 62.10 x 52 = 3,229.20; Income Support
(73.10 + 34.60) x 52 = 5,600.40, less 3,229.20, = 2,371.20; Child Tax Credit
545.34 + 5 x 2,781.60 = 14,453.34; Child Benefit 3,926; Housing Benefit 9,000.
In all 32,979.74, or 29,750.54 without the Carer's Allowance. In 2016-17, with
365 days, Child Tax Credit is 547.50 + 5 x 2,781.30 = 14,454, or 0.66 more. The
limit was 500 a week, 26,000.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from policyengine_core.reforms import Reform
from policyengine_uk import Simulation

REGIONS = ["NORTHERN_IRELAND", "WALES", "SCOTLAND", "LONDON"]
EXEMPTION = "gov.dwp.benefit_cap_carer_exemption_in_great_britain"


def situation(year, units):
    """Made-up lone parents, each in a council home of their own."""
    people, benunits, households = {}, {}, {}
    for i, unit in enumerate(units):
        carer = unit.get("carer", True)
        uc = unit.get("uc", False)
        people[f"a{i}"] = {
            "age": {year: 35},
            "care_hours": {year: 35 if carer else 0},
            "carers_allowance_reported": {year: 3_229.20 if carer else 0},
            "income_support_reported": {year: 0 if uc else 1},
            "child_tax_credit_reported": {year: 0 if uc else 1},
            "housing_benefit_reported": {year: 0 if uc else 1},
        }
        members = [f"a{i}"]
        for j, age in enumerate(unit.get("children", [3, 4, 5, 6, 7])):
            people[f"c{i}_{j}"] = {"age": {year: age}}
            members.append(f"c{i}_{j}")
        benunits[f"b{i}"] = {"members": members, "would_claim_uc": {year: uc}}
        households[f"h{i}"] = {
            "members": members,
            "region": {year: unit["region"]},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "rent": {year: unit.get("rent", 9_000)},
        }
    return {"people": people, "benunits": benunits, "households": households}


@pytest.mark.parametrize("year", [2015, 2016, 2017])
def test_housing_benefit_cap(year):
    units = [dict(region=region) for region in REGIONS]
    simulation = Simulation(situation=situation(year, units))
    counted = simulation.calculate("benefit_cap_welfare_benefits", year)
    exempt = simulation.calculate("is_housing_benefit_benefit_cap_exempt", year)
    if year == 2017:
        np.testing.assert_array_equal(exempt, True)
        assert np.ptp(counted) < 0.01
    else:
        total = 32_979.74 if year == 2015 else 32_980.40
        np.testing.assert_allclose(
            counted, [total - 3_229.20, total, total, total], atol=0.01
        )
        np.testing.assert_array_equal(exempt, [True, False, False, False])
        reduction = simulation.calculate("housing_benefit_benefit_cap_reduction", year)
        # 6,979.74 or 6,980.40 over 500 x 52 = 26,000, in London too.
        np.testing.assert_allclose(reduction, [0, *[total - 26_000] * 3], atol=0.01)


@pytest.mark.parametrize("year,exempts", [(2015, False), (2016, False), (2017, True)])
def test_universal_credit_cap(year, exempts):
    """The carer element is in the award, and gives no exemption at first."""
    units = [dict(region="WALES", uc=True), dict(region="WALES", uc=True, carer=False)]
    simulation = Simulation(situation=situation(year, units))
    assert simulation.calculate("uc_carer_element", year)[0] > 0
    exempt = simulation.calculate("is_uc_benefit_cap_exempt", year)
    np.testing.assert_array_equal(exempt, [exempts, False])
    counted = simulation.calculate("uc_benefit_cap_welfare_benefits", year)
    award = simulation.calculate("universal_credit_pre_benefit_cap", year)
    child_benefit = simulation.calculate("child_benefit", year, map_to="benunit")
    allowance = simulation.calculate("carers_allowance", year, map_to="benunit")
    assert allowance[0] > 3_000
    np.testing.assert_allclose(
        counted, award + child_benefit + (not exempts) * allowance, atol=0.02
    )


def test_reform_can_bring_the_exemption_forward():
    reform = Reform.from_dict({EXEMPTION: {"2015": True}}, country_id="uk")
    simulation = Simulation(
        situation=situation(2015, [dict(region="WALES")]), reform=reform
    )
    assert simulation.calculate("benefit_cap_reduction", 2015)[0] == 0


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
                "region": st.sampled_from(REGIONS),
                "carer": st.booleans(),
                "uc": st.booleans(),
                "children": st.lists(st.integers(0, 15), max_size=6),
                "rent": st.sampled_from([0, 5_000, 20_000]),
            }
        ),
        min_size=8,
        max_size=16,
    ),
    year=st.sampled_from([2015, 2016, 2017, 2025]),
)
def test_a_carer_in_great_britain_is_capped_only_before_the_change(units, year):
    units = [dict(region="WALES"), *units]
    simulation = Simulation(situation=situation(year, units))
    exempt = np.where(
        [unit.get("uc", False) for unit in units],
        simulation.calculate("is_uc_benefit_cap_exempt", year),
        simulation.calculate("is_housing_benefit_benefit_cap_exempt", year),
    )
    expected = [
        unit.get("carer", True)
        and (year >= 2017 or unit["region"] == "NORTHERN_IRELAND")
        for unit in units
    ]
    np.testing.assert_array_equal(exempt, expected)
