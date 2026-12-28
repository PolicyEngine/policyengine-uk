"""Throwaway: compares three versions of the contributions tool."""

import gc
import random
import resource
import time
import warnings

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests import zz_old, zz_small
from policyengine_uk.utils import dependencies as big

warnings.filterwarnings("ignore")
Y = 2026


def sit(people, hh=None, bu=None):
    names = list(people)
    return {
        "people": {n: {k: {Y: v} for k, v in p.items()} for n, p in people.items()},
        "benunits": {
            "b": {"members": names, **{k: {Y: v} for k, v in (bu or {}).items()}}
        },
        "households": {
            "h": {"members": names, **{k: {Y: v} for k, v in (hh or {}).items()}}
        },
    }


HOUSEHOLDS = {
    "earner_child": sit({"a": {"age": 40, "employment_income": 40_000}, "c": {"age": 3}}),
    "uc_renter": sit(
        {"a": {"age": 30, "employment_income": 12_000}, "c": {"age": 5}, "d": {"age": 8}},
        {"rent": 9_000, "council_tax": 1_500, "region": "NORTH_WEST"},
        {"would_claim_uc": True},
    ),
    "pensioners": sit(
        {
            "a": {"age": 70, "state_pension_reported": 9_000, "private_pension_income": 3_000},
            "b": {"age": 68, "state_pension_reported": 6_000, "savings_interest_income": 500},
        },
        {"rent": 6_000, "council_tax": 1_400, "region": "WALES"},
        {"would_claim_pc": True},
    ),
    "high_earner_couple": sit(
        {
            "a": {"age": 45, "employment_income": 130_000, "personal_pension_contributions": 8_000},
            "b": {"age": 43, "self_employment_income": 25_000, "dividend_income": 4_000},
            "c": {"age": 10},
        },
        {"region": "SCOTLAND", "council_tax": 2_500},
    ),
}
MAIN_TARGETS = [
    "household_net_income", "hbai_household_net_income", "household_benefits",
    "household_tax", "income_tax", "ni_employee", "national_insurance",
    "universal_credit", "uc_income_reduction", "child_benefit", "pension_credit",
    "earned_income", "total_income", "adjusted_net_income", "ni_class_1_employee",
    "child_benefit_entitlement", "council_tax_benefit", "housing_benefit",
    "gov_balance", "marginal_tax_rate", "state_pension",
]


def run(module, sim, target):
    import signal

    def stop(*_):
        raise TimeoutError("over 30 s")

    start = time.time()
    signal.signal(signal.SIGALRM, stop)
    signal.alarm(30)
    try:
        out = module.calculate_dependency_contributions(sim, target, Y)
        return dict(out), time.time() - start
    except Exception as error:
        return f"{type(error).__name__}: {str(error)[:150]}", time.time() - start
    finally:
        signal.alarm(0)


def same(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return isinstance(a, str) and isinstance(b, str)
    return set(a) == set(b) and all(
        abs(float(a[k]) - float(b[k])) <= 0.02 + 2e-6 * abs(float(a[k]))
        or (np.isnan(a[k]) and np.isnan(b[k]))
        for k in a
    )


def fresh(name):
    sim = Simulation(situation=HOUSEHOLDS[name], trace=True)
    return sim


def stored(sim):
    return {
        (n, b, str(p)): np.array(sim.get_holder(n).get_array(p, b))
        for n in sim.tax_benefit_system.variables
        for b, p in sim.get_holder(n).get_known_branch_periods()
    }


def short(x):
    if isinstance(x, str):
        return x[:170]
    return {k: round(float(v), 2) for k, v in x.items() if abs(float(v)) > 0.005}


def diff(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return f"{short(a)} | {short(b)}"
    return {
        k: (round(float(a.get(k, np.nan)), 2), round(float(b.get(k, np.nan)), 2))
        for k in {**a, **b}
        if k not in a or k not in b or abs(float(a[k]) - float(b[k])) > 0.02
    }


@pytest.mark.parametrize("name", list(HOUSEHOLDS))
def test_main_targets(name):
    lines, alike = [], []
    for target in MAIN_TARGETS:
        old, _ = run(zz_old, fresh(name), target)
        sim = fresh(name)
        sim.calculate(target, Y)
        before = stored(sim)
        small, ts = run(zz_small, sim, target)
        after = stored(sim)
        kept = before.keys() == after.keys() and all(
            np.array_equal(before[k], after[k]) for k in before
        )
        new, tb = run(big, sim, target)
        verdict = (
            f"old{'=' if same(old, new) else '#'}pr small{'=' if same(small, new) else '#'}pr"
        )
        line = f"{target} {verdict} kept={kept} {ts:.0f}s/{tb:.0f}s"
        if not same(old, new):
            line += f" OLD|PR {str(diff(old, new))[:300]}"
        if not same(small, new):
            line += f" SMALL|PR {str(diff(small, new))[:300]}"
        if same(old, new) and same(small, new) and kept:
            alike.append(target)
        else:
            lines.append(line)
    raise AssertionError(f"MAIN {name} all three alike: {alike}\n" + "\n".join(lines))


@pytest.mark.parametrize("name", list(HOUSEHOLDS))
def test_sweep(name):
    began = time.time()
    sim = fresh(name)
    sim.calculate("household_net_income", Y)
    sim.calculate("gov_balance", Y)
    seen, stack = {}, list(sim.tracer.trees)
    while stack:
        node = stack.pop()
        seen[node.name] = max(seen.get(node.name, 0), len(node.children))
        stack.extend(node.children)
    system = sim.tax_benefit_system
    targets = sorted(
        n for n in seen
        if 0 < seen[n] <= 25 and system.variables[n].value_type in (float, int) and
        (system.variables[n].formulas or system.variables[n].adds or system.variables[n].subtracts)
    )
    random.Random(2817).shuffle(targets)
    start, counts, bad = time.time(), {}, []
    times = [0.0, 0.0]
    slow, rss, setup = [], [], round(time.time() - began)
    for target in targets:
        if time.time() - start > 150:
            break
        small, ts = run(zz_small, sim, target)
        new, tb = run(big, sim, target)
        times[0] += ts
        times[1] += tb
        slow.append((round(tb), round(ts), target))
        gc.collect()
        rss.append(round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1))
        key = (
            ("raises" if isinstance(small, str) else "gives"),
            ("raises" if isinstance(new, str) else "gives"),
            same(small, new),
        )
        counts[key] = counts.get(key, 0) + 1
        if not same(small, new):
            bad.append(f"{target}: {str(diff(small, new))[:260]}")
    raise AssertionError(
        f"SWEEP {name} of {len(targets)} targets (small, pr, same): {counts} seconds {times} setup {setup} GB {rss[:1]}-{rss[-1:]} slowest(pr,small) {sorted(slow)[-4:]} total {round(time.time() - began)}\n"
        + "\n".join(bad[:25])
    )


def test_lists():
    sim = Simulation(situation={"age": 30})
    out = []
    for v in ["ni_class_1_employee", "child_benefit_respective_amount", "income_tax"]:
        got = sim.get_variable_dependencies(v)
        out.append(f"{v}: {len(got)} entries, {len(set(got))} names {sorted(set(got))[:4]}")
    raise AssertionError("LISTS\n" + "\n".join(out))


def test_sweep_old_marginal_rate():
    one = {"a": {"age": 40, "employment_income": 30_000}}
    HOUSEHOLDS["one"] = sit(one)
    sim = fresh("one")
    rate = sim.calculate("marginal_tax_rate", Y)
    out = [f"rate {rate}"]
    for module in (zz_old, zz_small, big):
        out.append(str(short(run(module, fresh("one"), "marginal_tax_rate")[0])))
    raise AssertionError("RATE\n" + "\n".join(out))
