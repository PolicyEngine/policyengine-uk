"""Throwaway check: not for the pull request."""

import numpy as np

from policyengine_uk import Simulation


def old_rule(person, period, couple=None):
    if couple is None:
        couple = person("is_claimant_or_partner", period)
    first = person("is_benunit_head", period) * 1_000 + person("age", period)
    return couple & (person.get_rank(person.benunit, -first, condition=couple) == 0)


def build(hours, pay, component):
    people = {}
    for i, name in enumerate("ab"):
        people[name] = {
            "age": {2025: [60, 24][i]},
            "is_claimant_or_partner": {2025: True},
            "is_benunit_head": {2025: i == 0},
            "weekly_hours": {2025: [hours, 0][i]},
            "employment_income": {2025: [pay, 0][i]},
        }
        if component is not None:
            people[name]["esa_includes_support_component"] = {2025: i == component}
    return Simulation(
        situation={
            "people": people,
            "benunits": {"u": {"members": ["a", "b"], "esa_income": {2025: 4_000}}},
            "households": {
                "h": {
                    "members": ["a", "b"],
                    "region": {2025: "NORTH_EAST"},
                    "tenure_type": {2025: "RENT_FROM_COUNCIL"},
                    "rent": {2025: 24_000},
                }
            },
        }
    )


def test_marginal_rates(monkeypatch):
    lines = []
    for component in (None, 0, 1):
        results = []
        for rule in ("new", "old"):
            sim = build(15, 9_600, component)
            with monkeypatch.context() as patch:
                if rule == "old":
                    for name in [
                        "has_own_esa_award",
                        "is_on_income_related_esa",
                        "is_housing_benefit_benefit_cap_exempt_specified_benefit",
                        "is_uc_benefit_cap_exempt_specified_benefit",
                        "cold_weather_payment",
                    ]:
                        variable = sim.tax_benefit_system.get_variable(name)
                        for formula in variable.formulas.values():
                            space = formula.__globals__
                            if "holds_couple_esa_award" in space:
                                space = space["holds_couple_esa_award"].__globals__
                            patch.setitem(space, "holds_entered_esa_award", old_rule)
                results.append(
                    {
                        name: np.round(np.asarray(sim.calculate(name, 2025), float), 4).tolist()
                        for name in [
                            "esa_income_claimant_remunerative_work",
                            "cold_weather_payment",
                            "household_net_income",
                            "marginal_tax_rate",
                        ]
                    }
                )
        lines.append(f"{component}: {results}")
    raise AssertionError("\n".join(lines))
