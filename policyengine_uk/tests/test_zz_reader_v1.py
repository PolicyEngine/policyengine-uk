"""Throwaway: a reader's sweep for one pull request. Not for merging."""

import time
import warnings
from datetime import date

import numpy as np
import pytest

from policyengine_uk import Simulation

warnings.simplefilter("ignore")
SUB = "net_income_before_trade_loss_relief"
PARTS = 12


def dated(inputs, year):
    return {k: v if isinstance(v, dict) else {year: v} for k, v in inputs.items()}


TARGETS = [
    # England: a couple with two children, renting, one Plan 2 borrower.
    (
        [[dict(age=34, employment_income=34_426.71, student_loan_plan="PLAN_2",
               savings_interest_income=1_172.67, dividend_income=1_021.01, gift_aid=100),
          dict(age=33, employment_income=9_000, childcare_expenses=3_000),
          dict(age=8), dict(age=3)]],
        dict(region="LONDON", rent=15_000, council_tax=1_500, corporate_wealth=5_000,
             domestic_energy_consumption=1_800),
    ),
    # Scotland: a disabled adult and carer, with another adult's family.
    (
        [[dict(age=45, pip_dl_points=9, pip_m_points=9),
          dict(age=44, care_hours=40, employment_income=4_000), dict(age=12)],
         [dict(age=22, employment_income=18_000, student_loan_plan="PLAN_4")]],
        dict(region="SCOTLAND", rent=6_000, council_tax=1_300),
    ),
    # Wales: a pensioner couple.
    (
        [[dict(age=74, state_pension_reported=9_000, private_pension_income=3_000.55),
          dict(age=70, state_pension_reported=6_000)]],
        dict(region="WALES", council_tax=1_600, main_residence_value=180_000),
    ),
    # Northern Ireland: a self-employed single parent with a rental.
    (
        [[dict(age=30, self_employment_income=21_000.4, property_income=4_000,
               student_loan_plan="PLAN_2"), dict(age=5)]],
        dict(region="NORTHERN_IRELAND", rent=5_000),
    ),
]  # fmt: skip


def build(homes, year):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, (families, household) in enumerate(homes):
        everyone = []
        for f, family in enumerate(families):
            people, unit = family if isinstance(family, tuple) else (family, {})
            names = [f"p{h}_{f}_{i}" for i in range(len(people))]
            s["people"].update(zip(names, (dated(p, year) for p in people)))
            s["benunits"][f"b{h}_{f}"] = {"members": names, **dated(unit, year)}
            everyone += names
        s["households"][f"h{h}"] = {"members": everyone, **dated(household, year)}
    return Simulation(situation=s)


SYSTEM = None


def system():
    global SYSTEM
    if SYSTEM is None:
        SYSTEM = build(TARGETS[:1], 2026).tax_benefit_system
    return SYSTEM


def candidates():
    build(TARGETS, 2026)
    result = []
    for name, v in sorted(system().variables.items()):
        if name.endswith("_id") or name in ("benefit_cap_welfare_benefits", "date_of_birth") or v.definition_period not in ("year", "month", "eternity"):
            continue
        if v.value_type is bool:
            value = not v.default_value
        elif v.value_type in (float, int):
            value = int(v.default_value or 0) + (1 if v.unit == "/1" else 1_000)
            if v.value_type is int:
                value = int(v.default_value or 0) + 1
        elif v.value_type is date or v.value_type is str:
            continue
        else:
            members = [m.name for m in v.possible_values]
            value = next((m for m in members if m != v.default_value.name), None)
            if value is None:
                continue
        result.append((name, v.entity.key, value))
    return result


def neighbour(entry, when):
    name, entity, value = entry
    person = dict(age=36, employment_income=20_000, student_loan_plan="PLAN_2")
    unit, house = {}, dict(region="SCOTLAND" if hash(len(name)) % 2 else "LONDON", rent=4_000)
    {"person": person, "benunit": unit, "household": house}[entity][name] = {when: value}
    return [([person, dict(age=6)], unit)], house


SKIP = ("_id", "poverty", "uk_total_", "decile", "quintile", "percentile")


def pieces(sim, year):
    result = {}
    for name, v in sim.tax_benefit_system.variables.items():
        if any(s in name for s in SKIP) or v.definition_period != "year":
            continue
        try:
            result[name] = np.asarray(sim.calculate(name, year))
        except Exception as e:
            result[name] = type(e).__name__
    return result


def counts(targets):
    people = sum(len(f) for t in targets for f in t[0])
    return {"person": people, "benunit": sum(len(t[0]) for t in targets), "household": len(targets)}


ALONE = {}


def alone(year, asked):
    if (year, asked) not in ALONE:
        ALONE[year, asked] = [pieces(build([t], year), asked) for t in TARGETS]
    return ALONE[year, asked]


def compare(entries, year, asked, when):
    """The variables of the four homes that differ from each alone."""
    try:
        sim = build(TARGETS + [neighbour(e, when) for e in entries], year)
    except Exception as e:
        return {"BUILD": type(e).__name__}
    got = pieces(sim, asked)
    size = counts(TARGETS)
    wrong = {}
    for name, value in got.items():
        entity = sim.tax_benefit_system.variables[name].entity.key
        parts = [a[name] for a in alone(year, asked)]
        if isinstance(value, str):
            if not any(isinstance(p, str) for p in parts):
                wrong[name] = value
            continue
        if any(isinstance(p, str) for p in parts):
            continue
        want = np.concatenate(parts)
        have = value[: size[entity]]
        if want.dtype.kind == "f":
            same = np.isclose(want, have, rtol=2e-6, atol=0.005, equal_nan=True)
        else:
            same = want == have
        if not same.all():
            i = int(np.argmin(same))
            wrong[name] = f"[{i}] {want[i]} -> {have[i]}"
    return wrong


@pytest.mark.parametrize("part", range(PARTS))
def test_sweep(part):
    start = time.time()
    # Entered for the year asked; or entered the year before.
    year, when = 2026, 2026 if part % 2 == 0 else 2025
    entries = candidates()[part // 2 :: PARTS // 2]
    todo = [entries[i : i + 60] for i in range(0, len(entries), 60)]
    done, found, singles, late = 0, [], [], 0
    seen = {}
    while todo:
        if time.time() - start > 1_000 * 4 / PARTS * 0.95:
            late = sum(map(len, todo))
            break
        group = todo.pop(0)
        wrong = compare(group, year, year, when)
        if not wrong:
            done += len(group)
        elif len(group) == 1:
            done += 1
            found.append(group[0][0])
            seen[group[0][0]] = wrong
        else:
            half = -(-len(group) // 3)
            todo[:0] = [group[i : i + half] for i in range(0, len(group), half)]
    lines = [
        f"SWEEP part {part} entered {when}: {len(entries)} variables, {done} done, {late} not reached, "
        f"{len(found)} move somebody, {time.time() - start:.0f} s"
    ]
    for name in found[:5]:
        w = seen[name]
        lines.append(f"   {name}: {len(w)} {list(w.items())[:2]}"[:260])
    if len(found) > 5:
        lines.append("   also " + ", ".join(found[5:])[:350])
    pytest.fail("\n".join(lines), pytrace=False)
