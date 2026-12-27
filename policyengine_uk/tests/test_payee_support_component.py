"""Whose support component lifts the Housing Benefit cap when income-related
ESA is entered for a couple. Hand amounts for the North East in 2025-26: the
couple's limit is £22,020 (HB Regs 2006 reg 75CA(2)(d)), so £19,000 of Housing
Benefit and £4,800 of ESA lose £23,800 - £22,020 = £1,780, unless the ESA
includes a support component (reg 75F(1)(a))."""

import pytest

from policyengine_uk import Simulation

COMPONENT = "esa_includes_support_component"
ON_ESA = "is_on_income_related_esa"


def couple(first, second, reverse=False, **award):
    people = {"first": first, "second": second}
    if reverse:
        people = dict(reversed(people.items()))
    members = list(people)
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {2025: value} for key, value in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {
                "family": {
                    "members": members,
                    "would_claim_uc": {2025: False},
                    "would_claim_housing_benefit": {2025: True},
                    "housing_benefit_pre_benefit_cap": {2025: 19_000},
                    **{key: {2025: value} for key, value in award.items()},
                }
            },
            "households": {
                "home": {"members": members, "region": {2025: "NORTH_EAST"}}
            },
        }
    )
    return simulation


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "component,housing", [(None, 19_000), (True, 19_000), (False, 17_220)]
)
def test_mixed_age_couple(reverse, component, housing):
    # Only the 54-year-old can hold the award (Welfare Reform Act 2007
    # s.1(3)(c)). Nothing entered means that it includes the component.
    stated = {} if component is None else {COMPONENT: component}
    simulation = couple({"age": 69}, {"age": 54, **stated}, reverse, esa_income=4_800)
    assert simulation.calculate("esa_income", 2025).tolist() == [4_800]
    assert simulation.calculate(ON_ESA, 2025).tolist() == [reverse, not reverse]
    assert simulation.calculate("housing_benefit", 2025).tolist() == [housing]


@pytest.mark.parametrize("reverse", [False, True])
def test_head_keeps_an_award_beside_a_partners_contributory_esa(reverse):
    # The 45-year-old holds the couple's award, with the component. Their
    # partner's own contributory ESA has none, and it doesn't stop the claim.
    simulation = couple(
        {"age": 45, COMPONENT: True},
        {"age": 42, "esa_contrib": 2_600, COMPONENT: False},
        reverse,
        esa_income=4_800,
    )
    assert simulation.calculate(ON_ESA, 2025).tolist() == [not reverse, reverse]
    assert simulation.calculate("housing_benefit", 2025).tolist() == [19_000]
