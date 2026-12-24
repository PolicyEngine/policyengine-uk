"""Throwaway: every variable, for entered awards, under the new and the old rule."""

from itertools import product

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.system import system

READERS = [
    "has_own_esa_award",
    "is_on_income_related_esa",
    "is_housing_benefit_benefit_cap_exempt_specified_benefit",
    "is_uc_benefit_cap_exempt_specified_benefit",
]


def old_rule(person, period, couple=None):
    if couple is None:
        couple = person("is_claimant_or_partner", period)
    first = person("is_benunit_head", period) * 1_000 + person("age", period)
    return couple & (person.get_rank(person.benunit, -first, condition=couple) == 0)


def spaces(simulation):
    found = []
    for name in READERS + ["cold_weather_payment"]:
        variable = simulation.tax_benefit_system.get_variable(name)
        for formula in variable.formulas.values():
            space = formula.__globals__
            if "holds_couple_esa_award" in space:
                space = space["holds_couple_esa_award"].__globals__
            assert "holds_entered_esa_award" in space, name
            found.append(space)
    return found


def build(year, component, minimal):
    people, benunits, households, facts = {}, {}, {}, []
    cases = product(
        [(45, 42), (42, 45), (45, 17), (17, 45), (70, 45), (45, 70)],
        [(0, 0), (20, 0), (0, 20), (25, 0), (0, 25), (20, 20)],
        (None, 0, 1),
        (False, True),
        (None, 0, 1),
        (None, 0, 1),
    )
    for n, (ages, hours, head, uc, disabled, student) in enumerate(cases):
        facts.append((ages, hours, head, uc, disabled, student))
        m = [f"p{n}_{i}" for i in (0, 1)]
        for i in (0, 1):
            one = {
                "age": {year: ages[i]},
                "is_claimant_or_partner": {year: True},
                "weekly_hours": {year: hours[i]},
                "employment_income": {year: 400 * hours[i]},
            }
            if head is not None:
                one["is_benunit_head"] = {year: i == head}
            if disabled is not None:
                one["is_disabled_for_benefits"] = {year: i == disabled}
            if student == i:
                one["current_education"] = {year: "TERTIARY"}
            if component is not None:
                one["esa_includes_support_component"] = {year: i == component}
            people[m[i]] = one
        kids = [f"p{n}_k{k}" for k in range(3)]
        for k in kids:
            people[k] = {
                "age": {year: 8},
                "is_claimant_or_partner": {year: False},
                "childcare_expenses": {year: 1_000},
            }
        benunits[f"b{n}"] = {
            "members": m + kids,
            "would_claim_uc": {year: uc},
            "esa_income": {year: 4_000},
        }
        households[f"h{n}"] = {
            "members": m + kids,
            "region": {year: ["NORTH_EAST", "NORTHERN_IRELAND", "SCOTLAND"][n % 3]},
            "tenure_type": {year: "RENT_FROM_COUNCIL"},
            "rent": {year: 24_000},
            "council_tax": {year: 1_500},
        }
    return Simulation(
        situation={"people": people, "benunits": benunits, "households": households}
    ), facts


def every_variable(simulation, year):
    values, errors = {}, {}
    for name, variable in simulation.tax_benefit_system.variables.items():
        try:
            values[name] = np.asarray(simulation.calculate(name, year))
        except Exception as error:
            errors[name] = f"{type(error).__name__}: {str(error)[:80]}"
    return values, errors


@pytest.mark.parametrize("year", [2025, 2026, 2027])
@pytest.mark.parametrize("component", [None, 0])
def test_look(year, component, monkeypatch):
    lines = []
    sim, facts = build(year, component, True)
    new, new_errors = every_variable(sim, year)
    sim, _ = build(year, component, True)
    for space in spaces(sim):
        monkeypatch.setitem(space, "holds_entered_esa_award", old_rule)
    old, old_errors = every_variable(sim, year)
    lines.append(
        f"{year} {component} variables {len(new)} errors new {len(new_errors)} old {len(old_errors)}"
        f" only new {sorted(set(new_errors) - set(old_errors))} {list(new_errors.items())[:3]}"
    )
    moved = []
    for name in new:
        if name in old and not np.array_equal(new[name], old[name]):
            if new[name].dtype.kind in "biuf":
                a, b = new[name].astype(float), old[name].astype(float)
                moved.append(f"{name}(+{(a > b).sum()} -{(a < b).sum()})")
            else:
                moved.append(name)
    lines.append(f"{year} {component} moved: " + " ".join(moved))
    for cap in READERS[2:]:
        lost = np.flatnonzero(old[cap].astype(bool) & ~new[cap].astype(bool))
        gained = np.flatnonzero(~old[cap].astype(bool) & new[cap].astype(bool))
        lines.append(
            f"{year} {component} {cap[3:12]} lost {len(lost)} gained {len(gained)} "
            f"lost at {[facts[i] for i in lost[:4]]} ages {sorted({facts[i][0] for i in lost})}"
        )
    out = " || ".join(lines)
    raise AssertionError("\n".join(out[i : i + 340] for i in range(0, len(out), 340)))
