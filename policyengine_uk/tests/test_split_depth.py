"""The split election must also work deep inside a benefit calculation."""

import sys

import pytest

from policyengine_uk.tests.test_structural_reform_periods import (
    NEUTRAL,
    construct,
    couple,
    money,
    side_by_side,
)


@pytest.mark.parametrize("mixed", [False, True])
def test_winter_fuel_allowance_with_income_split(mixed):
    homes = {}
    for index in range(10):
        if mixed:
            home = couple(
                (80_000 - index * 4_000, index * 2_300), child=index >= 3, years=(2017,)
            )
            earner = home["people"]["person1"]
            earner["property_income"] = {2017: index * 720}
            earner["savings_interest_income"] = {2017: index * 500}
            home["people"]["person2"]["self_employment_income"] = {
                2017: (index - 3) * 810
            }
        else:
            home = couple(years=(2017,))
            home["benunits"]["benunit"]["universal_credit"] = {2017: 0}
        if index < 3:
            for person in home["people"].values():
                person["age"] = {2017: 72}
                person["date_of_birth"] = {2017: 19451006}
        homes[str(index)] = home
    sim = construct(side_by_side(**homes), {NEUTRAL: {"2017-01-01.2030-12-31": True}})
    limit = sys.getrecursionlimit()
    # Three eligible couples under 80 receive £200 per household.
    assert money(sim, "winter_fuel_allowance", 2017).sum() == pytest.approx(
        600, abs=0.01
    )
    assert sys.getrecursionlimit() == limit


def test_split_comparison_restores_limit_on_error(monkeypatch):
    sim = construct(couple(), {NEUTRAL: {"2026": True}})
    limit = sys.getrecursionlimit()

    def interrupt(name):
        assert name == "cps_separate_income"
        raise RuntimeError("comparison interrupted")

    monkeypatch.setattr(sim, "get_branch", interrupt)
    with pytest.raises(RuntimeError, match="comparison interrupted"):
        sim.calculate("cps_elects_to_split_income", 2026)
    assert sys.getrecursionlimit() == limit
