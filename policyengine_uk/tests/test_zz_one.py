"""Throwaway check: drawn homes under current law and parameter reforms."""

import hashlib
import multiprocessing
import sys
import tempfile
import time

import numpy as np
import pytest

from policyengine_uk import Simulation

OUT = [
    "income_tax",
    "makes_marriage_allowance_election",
    "marriage_allowance_relinquished",
    "marriage_allowance_tax_reduction",
    "uses_property_allowance",
    "CB_HITC",
    "winter_fuel_payment_charge",
    "pension_credit",
    "universal_credit",
    "household_net_income",
]
TAX = "gov.hmrc.income_tax."
REFORMS = {
    "law": None,
    "bands": lambda y: {
        TAX + "allowances.personal_allowance.amount": {str(y): 6_000},
        TAX + "rates.uk[0].rate": {str(y): 0.31},
    },
    "none": lambda y: {TAX + "allowances.personal_allowance.amount": {str(y): 0}},
}


def homes(year, count):
    rng = np.random.default_rng(1000 + year)
    people, units, places = {}, {}, {}

    def pick(*x):
        return float(rng.choice(x))

    for i in range(count):
        members = []
        for u in range(1 + (i % 3 == 0)):
            names = [f"a{i}_{u}", f"b{i}_{u}"]
            for n in names:
                rent = pick(0, 0, 1_000, 1_000.5, 2_500, 12_000)
                values = {
                    "age": int(rng.choice([19, 42, 65, 66, 80, 93])),
                    "employment_income": pick(
                        0, 0, 11_310, 12_570, 15_000, 50_270, 61_000, 101_000
                    ),
                    "self_employment_income": pick(0, 0, 0, -3_000, 1_000, 9_000),
                    "private_pension_income": pick(0, 0, 1_260, 11_000, 20_000),
                    "state_pension_reported": pick(0, 0, 11_500),
                    "savings_interest_income": pick(0, 0, 999, 5_001, 20_000),
                    "dividend_income": pick(0, 0, 500, 2_000, 38_000),
                    "gift_aid": pick(0, 0, 0, 800),
                    "blind_persons_allowance": pick(0, 0, 0, 0, 3_000),
                    "employee_pension_contributions": pick(0, 0, 0, 2_000),
                    "property_rental_income": rent,
                    "property_income": rent * pick(1, 0.7, -0.1),
                    "property_finance_costs": rent * pick(0, 0.02, 0.5),
                }
                people[n] = {k: {year: v} for k, v in values.items()}
            kids = [f"k{i}_{u}_{c}" for c in range(int(rng.choice([0, 0, 1, 3])))]
            for k in kids:
                people[k] = {"age": {year: int(rng.choice([0, 7, 15]))}}
            units[f"u{i}_{u}"] = {
                "members": names + kids,
                "is_married": {year: bool(rng.random() < 0.85)},
            }
            members += names + kids
        places[f"h{i}"] = {
            "members": members,
            "region": {
                year: ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"][i % 4]
            },
        }
    return {"people": people, "benunits": units, "households": places}


DEEPEST = [0]
calculate = Simulation.calculate


def deep(self, *args, **kwargs):
    frame, depth = sys._getframe(), 0
    while frame:
        frame, depth = frame.f_back, depth + 1
    DEEPEST[0] = max(DEEPEST[0], depth)
    return calculate(self, *args, **kwargs)


def chunk(year, k, size=10):
    whole = homes(year, 100)
    names = list(whole["households"])[k * size : (k + 1) * size]
    places = {n: whole["households"][n] for n in names}
    members = {m for h in places.values() for m in h["members"]}
    return {
        "people": {n: d for n, d in whole["people"].items() if n in members},
        "benunits": {
            n: d for n, d in whole["benunits"].items() if set(d["members"]) <= members
        },
        "households": places,
    }


def child(reform, k, path):
    sys.setrecursionlimit(1_000)
    try:
        s = Simulation(situation=chunk(2026, k, 1), reform=REFORMS[reform](2026))
        x = np.asarray(s.calculate("income_tax", 2026))
        text = f"{hashlib.sha256(x.tobytes()).hexdigest()[:8]}/{x.sum():.0f}"
    except Exception as e:
        text = type(e).__name__ + " " + str(e)[:40]
    with open(path, "a") as f:
        f.write(text)
        if "Recursion" in text:
            f.write("\nE   HOME " + str(chunk(2026, k, 1)))


@pytest.mark.parametrize("k", range(30, 40))
@pytest.mark.parametrize("reform", ["none"])
def test_chunk(reform, k):
    path = tempfile.mktemp()
    open(path, "w").close()
    p = multiprocessing.get_context("fork").Process(target=child, args=(reform, k, path))
    p.start()
    p.join(260)
    if p.is_alive():
        p.kill()
        p.join()
    pytest.fail(f"E   CHUNK {reform} {k}: {open(path).read()}", pytrace=False)


def count(year, reform, k, path):
    made = []
    calls = [0]
    get_branch = Simulation.get_branch

    def counting(self, *args, **kwargs):
        calls[0] += 1
        return calculate(self, *args, **kwargs)

    def branching(self, name="branch", *args, **kwargs):
        made.append(name.rstrip("_"))
        return get_branch(self, name, *args, **kwargs)

    Simulation.calculate = counting
    Simulation.get_branch = branching
    change = REFORMS[reform]
    start = time.process_time()
    s = Simulation(situation=chunk(year, k), reform=change and change(year))
    x = np.asarray(s.calculate("income_tax", year))
    spent = time.process_time() - start
    names = {n: made.count(n) for n in sorted(set(made))}
    with open(path, "a") as f:
        f.write(f"{x.sum():.0f} calls {calls[0]} branches {len(made)} cpu {spent:.0f}s {names}")


@pytest.mark.parametrize(
    "case", [(2026, "bands", 1), (2026, "bands", 5), (2026, "bands", 6), (2026, "law", 1), (2024, "bands", 1)]
)
def test_count(case):
    path = tempfile.mktemp()
    open(path, "w").close()
    p = multiprocessing.get_context("fork").Process(target=count, args=(*case, path))
    p.start()
    p.join(900)
    if p.is_alive():
        p.kill()
        p.join()
    pytest.fail(f"E   COUNT {case}: {open(path).read()}", pytrace=False)
