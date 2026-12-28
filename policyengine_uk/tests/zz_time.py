"""Throwaway timing, not for merging: made-up homes only."""

import json
import resource
import sys
import time
import gc
from collections import Counter

import numpy as np
import pandas as pd

from policyengine_uk import Microsimulation as Sim
from policyengine_uk.data.dataset_schema import UKSingleYearDataset
from policyengine_uk.model_api import Scenario
from policyengine_uk.utils import prepared_baseline as helper


def homes(path, count=200):
    rng = np.random.default_rng(2862)
    adults, children = rng.integers(1, 3, count), rng.integers(0, 4, count)
    size = adults + children
    home = np.repeat(np.arange(1, count + 1), size)
    place = np.concatenate([np.arange(n) for n in size])
    adult = place < np.repeat(adults, size)
    people = len(home)
    old = np.repeat(rng.random(count) < 0.25, size)

    def money(share, top, who):
        return np.where(who & (rng.random(people) < share), rng.integers(0, top, people), 0) * 1.0

    age = np.where(adult, np.where(old, rng.integers(66, 95, people), rng.integers(19, 66, people)), rng.integers(0, 16, people))
    person = pd.DataFrame(
        {
            "person_id": np.arange(1, people + 1),
            "person_benunit_id": home * 10,
            "person_household_id": home * 100,
            "age": age,
            "is_parent": adult & (np.repeat(children, size) > 0),
            "employment_income": money(0.7, 130_000, adult & ~old),
            "self_employment_income": money(0.2, 60_000, adult),
            "private_pension_income": money(0.6, 30_000, adult & old),
            "savings_interest_income": money(0.3, 4_000, adult),
            "dividend_income": money(0.1, 20_000, adult),
            "employee_pension_contributions": money(0.4, 4_000, adult & ~old),
            "capital_gains_before_response": money(0.1, 50_000, adult),
        }
    )
    benunit = pd.DataFrame(
        {
            "benunit_id": np.arange(1, count + 1) * 10,
            "would_claim_uc": rng.random(count) < 0.7,
        }
    )
    household = pd.DataFrame(
        {
            "household_id": np.arange(1, count + 1) * 100,
            "household_weight": rng.integers(1, 5_000, count) * 1.0,
            "region": rng.choice(["LONDON", "WALES", "SCOTLAND", "NORTHERN_IRELAND", "NORTH_EAST"], count),
            "tenure_type": rng.choice(["OWNED_OUTRIGHT", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"], count),
            "rent": rng.integers(0, 14_000, count) * 1.0,
            "council_tax": rng.integers(0, 3_000, count) * 1.0,
            "full_rate_vat_consumption": rng.integers(0, 20_000, count) * 1.0,
        }
    )
    UKSingleYearDataset(person=person, benunit=benunit, household=household, fiscal_year=2025).save(str(path))
    return path



def main(mode, path, small):
    out = {}

    def reform(i):
        return Scenario(
            parameter_changes={
                "gov.hmrc.income_tax.allowances.personal_allowance.amount": 10_000 + 100 * i
            }
        )

    def consume(i, where, **options):
        gc.collect()
        t0 = time.perf_counter()
        world = Sim(dataset=where, scenario=reform(i), warn_on_missing_takeup_inputs=False, **options)
        t1 = time.perf_counter()
        if "60000" in str(path) and i in (2, 3):
            return [t1 - t0, 0, 0, 0.0, 0.0]
        one = np.asarray(world.calculate("household_net_income", 2026)).sum()
        t2 = time.perf_counter()
        two = np.asarray(world.baseline.calculate("household_net_income", 2026)).sum()
        t3 = time.perf_counter()
        print("##", i, round(t1 - t0, 2), round(t2 - t1, 2), round(t3 - t2, 2), rss(), flush=True)
        return [t1 - t0, t2 - t1, t3 - t2, float(one), float(two)]

    def rss():
        for line in open("/proc/self/status"):
            if line.startswith("VmRSS"):
                return int(line.split()[1]) // 1024

    consume(0, small)
    if mode == "fresh":
        out["uses"] = [consume(i, path) for i in range(5)]
    elif mode == "reuse":
        gc.collect()
        before = rss()
        t = time.perf_counter()
        prepared = Sim.prepare_baseline(dataset=path)
        out["prepare"] = time.perf_counter() - t
        print("## prepare", round(out["prepare"], 2), flush=True)
        gc.collect()
        out["token_mb"] = rss() - before
        out["uses"] = [consume(i, path, prepared_baseline=prepared) for i in range(5)]
    elif mode == "stages":
        held = [0.0, 0.0, 0]

        def watch(phase, info):
            if phase == "start":
                held[0] = time.perf_counter()
            else:
                held[1] += time.perf_counter() - held[0]
                held[2] += 1

        gc.callbacks.append(watch)

        def staged(label, act):
            gc.collect()
            held[1:] = [0.0, 0]
            t = time.perf_counter()
            result = act()
            out[label] = [round(time.perf_counter() - t, 2), round(held[1], 2), held[2]]
            return result

        for i in range(2):
            staged(f"no scenario {i}", lambda: Sim(dataset=path, warn_on_missing_takeup_inputs=False))
        prepared = staged("prepare", lambda: Sim.prepare_baseline(dataset=path))
        source = prepared._simulation
        for i in range(3):
            staged(f"copy {i}", lambda: helper._independent_copy(source))
        gc.disable()
        for i in range(3):
            staged(f"copy no gc {i}", lambda: helper._independent_copy(source))
        staged("no scenario no gc", lambda: Sim(dataset=path, warn_on_missing_takeup_inputs=False))
        pair = staged("clones no gc", lambda: [e.clone(clone_tax_benefit_system=True, trace=False) for e in (source, source.baseline)])
        pair[0].baseline = pair[1]
        memo = {}
        places = staged("match no gc", lambda: helper._match(source, pair[0], memo))
        kinds = Counter(type(p).__name__ for _, _, p in places)
        out["places"] = kinds.most_common(8)
        def fill():
            for owner, key, part in places:
                part = helper.copy.deepcopy(part, memo)
                if isinstance(key, helper.types.MemberDescriptorType):
                    key.__set__(owner, part)
                else:
                    owner[key] = part

        staged("fill no gc", fill)
        places = None
        staged("free memo no gc", lambda: memo.clear())
        gc.enable()
        staged("clones", lambda: [e.clone(clone_tax_benefit_system=True, trace=False) for e in (source, source.baseline)])
        memo = {}
        pair = [e.clone(clone_tax_benefit_system=True, trace=False) for e in (source, source.baseline)]
        pair[0].baseline = pair[1]
        staged("match", lambda: helper._match(source, pair[0], memo))
        out["objects"] = len(gc.get_objects())
        kinds = Counter()
        done, todo = set(), [source]
        while todo:
            x = todo.pop()
            if id(x) in done or isinstance(x, helper._SHARED):
                continue
            done.add(id(x))
            if id(x) in memo:
                kinds[type(x).__name__] += 1
            todo += gc.get_referents(x)
        out["kinds"] = kinds.most_common(12)
        out["identity"] = staged("identity", lambda: 0) or 0
        staged("identity", lambda: helper._identity(path, False, None, Sim, Sim._baseline_options, tuple(n for n, _ in prepared._identity.calendar_parameters)))
    else:
        parts = {}

        def timed(label, act, times=3):
            taken = []
            for _ in range(times):
                gc.collect()
                t = time.perf_counter()
                result = act()
                taken.append(time.perf_counter() - t)
            parts[label] = sorted(taken)[len(taken) // 2]
            return result

        timed("no scenario", lambda: Sim(dataset=path, warn_on_missing_takeup_inputs=False))
        prepared = Sim.prepare_baseline(dataset=path)
        source = prepared._simulation
        file = helper._local_source(path)
        from policyengine_uk.utils.aggregate_impact.dataset import sha256_file

        timed("copy, whole", lambda: helper._independent_copy(source))
        timed("clone sim", lambda: source.clone(clone_tax_benefit_system=True, trace=False))
        timed("clone inner", lambda: source.baseline.clone(clone_tax_benefit_system=True, trace=False))
        timed("clone sim, system shared", lambda: source.clone(clone_tax_benefit_system=False, trace=False))
        timed("system.clone", source.tax_benefit_system.clone)
        timed("identity, whole (twice each use)", lambda: helper._identity(path, False, None, Sim, Sim._baseline_options, tuple(n for n, _ in prepared._identity.calendar_parameters)))
        timed("uk digest", lambda: helper._package_fingerprint("policyengine_uk"))
        timed("core digest", lambda: helper._package_fingerprint("policyengine_core"))
        timed("file digest", lambda: sha256_file(file))
        timed("shared code", lambda: helper._shared_code(source))
        spent, match, whole = Counter(), [], helper.copy

        class Shim:
            Error = whole.Error

            @staticmethod
            def deepcopy(part, memo):
                known = id(part) in memo
                t = time.perf_counter()
                result = whole.deepcopy(part, memo)
                spent[type(part).__name__ + ("" if not known else " known")] += time.perf_counter() - t
                return result

        real = helper._match

        def matched(a, b, memo):
            n, t = len(memo), time.perf_counter()
            result = real(a, b, memo)
            match.append((type(a).__name__, round(time.perf_counter() - t, 3), len(memo) - n, len(result)))
            return result

        helper.copy, helper._match = Shim, matched
        gc.collect()
        helper._independent_copy(source)
        helper.copy, helper._match = whole, real
        parts["match"] = sum(m[1] for m in match)
        parts["deepcopy"] = sum(spent.values())
        out["match"] = match
        out["deepcopies"] = [(k, round(v, 3)) for k, v in spent.most_common(12)]
        keys = Counter()
        clone = source.clone(clone_tax_benefit_system=True, trace=False)
        memo = {}
        for owner, key, part in real(source, clone, memo):
            t = time.perf_counter()
            helper.copy.deepcopy(part, memo)
            keys[f"{type(owner).__name__}.{getattr(key, '__name__', key)}:{type(part).__name__}"] += time.perf_counter() - t
        out["places"] = [(k[:70], round(v, 3)) for k, v in keys.most_common(12)]
        out["parts"] = {k: round(v, 3) for k, v in parts.items()}
    out["peak_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    print("@@" + json.dumps(out))


if __name__ == "__main__":
    if sys.argv[1] == "make":
        homes(sys.argv[2], int(sys.argv[3]))
    else:
        main(*sys.argv[1:])
