"""Throwaway check: not for the pull request."""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
M = "miscellaneous_income"
PARTS = [
    f"{M}_from_overseas_pensions",
    f"{M}_from_trusts",
    f"{M}_from_royalties",
]
EARNED = "uc_individual_earned_income_before_mif"


def parent(year, child=5, nation="ENGLAND", age=35, **inputs):
    return dict(
        people={
            "a": {"age": {year: age}} | {k: {year: v} for k, v in inputs.items()},
            "c": {"age": {year: child}},
        },
        benunits={
            "b": {
                "members": ["a", "c"],
                "would_claim_uc": {year: True},
                "claims_all_entitled_benefits": {year: True},
                "uc_housing_costs_element": {year: 0},
                "uc_deduction_rate": {year: 0},
            }
        },
        households={
            "h": {
                "members": ["a", "c"],
                "country": {year: nation},
                "council_tax": {year: 0},
                "savings": {year: 0},
            }
        },
    )


def test_households():
    out = []

    def show(name, reform=None, **kw):
        sim = Simulation(situation=parent(2026, **kw), reform=reform)
        out.append(
            f"{name}: earned {float(sim.calculate(EARNED, 2026)[0]):.4f} unearned "
            f"{float(sim.calculate(f'uc_unearned_{M}', 2026)[0]):.4f} "
            f"UC {float(sim.calculate('universal_credit', 2026)[0]):.4f}"
        )

    pay = dict(employment_income=15600, employment_income_tax_paid=900)
    p1 = pay | {M: 1000.04, PARTS[2]: 1000.03}
    show("P1", **p1)
    show("P1 whole", **(p1 | {PARTS[2]: 1000.04}))
    show("P1 over by a penny", **(p1 | {PARTS[2]: 1000.05}))
    show(
        "P1 by three parts",
        **(pay | {M: 1000.04, PARTS[0]: 333.34, PARTS[1]: 333.34, PARTS[2]: 333.35}),
    )
    p2 = pay | {
        "child": 2,
        "self_employment_income": 900.01,
        M: 99.99,
        "income_not_otherwise_charged": 99.99,
    }
    show("P2 left out", **p2)
    show("P2 nil", **(p2 | {x: 0 for x in PARTS}))
    show("P2 negative part", **(p2 | {PARTS[1]: -5}))
    show("P2 with a penny of royalties", **(p2 | {M: 100.00, PARTS[2]: 0.01}))
    show("negative misc", **(pay | {M: -200, PARTS[2]: 100}))
    show("body before", **(pay | {M: 100}))
    show("body after", **(pay | {M: 100, PARTS[2]: 100}))

    from policyengine_core.reforms import Reform

    class Off(Reform):
        def apply(self):
            self.neutralize_variable(f"uc_unearned_{M}")

    show("neutralised", reform=Off, **(pay | {M: 100, PARTS[2]: 100}))
    for nation in ("WALES", "SCOTLAND", "NORTHERN_IRELAND"):
        show(nation, nation=nation, **p1)
    raise AssertionError("RESULT\nRESULT " + "\nRESULT ".join(out))


@pytest.mark.parametrize("seed", [1, 2])
def test_award_by_hand(seed):
    n, year = 4000, 2026
    rng = np.random.default_rng(seed)
    people, benunits, households = {}, {}, {}
    for i in range(n):
        s = parent(year)
        people |= {f"a{i}": s["people"]["a"], f"c{i}": s["people"]["c"]}
        benunits[f"b{i}"] = s["benunits"]["b"] | {"members": [f"a{i}", f"c{i}"]}
        households[f"h{i}"] = s["households"]["h"] | {"members": [f"a{i}", f"c{i}"]}
    sim = Simulation(
        situation=dict(people=people, benunits=benunits, households=households)
    )
    pay = np.where(rng.random(n) < 0.15, 0, rng.integers(1, 2600000, n))
    odd = np.where(
        rng.random(n) < 0.5,
        0,
        rng.choice([99998, 99999, 100000, 100001, 100002, 40000, 250000], n),
    )
    other = np.where(rng.random(n) < 0.6, 0, rng.choice([1, 2, 3, 5000, 300001], n))
    parts = [
        np.where(rng.random(n) < 0.4, 0, rng.integers(1, 250000, n)) for _ in range(3)
    ]
    excess = np.where(rng.random(n) < 0.2, rng.integers(1, 4, n), 0)
    parts[1] = np.where(rng.random(n) < 0.05, -700, parts[1])
    clean = sum(np.maximum(0, p) for p in parts)
    # some people enter parts that add to more than the whole
    whole = np.where(
        odd + other == 0, np.maximum(0, clean - excess), clean + odd + other
    )
    unearned = np.minimum(clean, whole)
    report = np.where(rng.random(n) < 0.5, rng.integers(0, 400000, n), -100)
    values = dict(
        employment_income=pay,
        employment_income_tax_paid=report,
        miscellaneous_income=whole,
        income_not_otherwise_charged=odd,
        **dict(zip(PARTS, parts)),
    )
    for name, v in values.items():
        full = np.zeros(2 * n)
        full[::2] = v / 100
        sim.set_input(name, year, full)
    rest = other + np.maximum(0, odd - 100000)
    estimate = 0.2 * np.maximum(0, pay + rest - 1257000)
    used = (pay > 0) & (report >= 0) & (rest == 0)
    tax = np.where(used, report, estimate)
    ni = 0.08 * np.maximum(0, pay - 1257000)
    # tax and NI come off employed earnings, which then stop at nil
    earned = np.maximum(0, pay + odd + other - tax - ni)
    award = np.maximum(0, 874608 - 0.55 * np.maximum(0, earned - 852000) - unearned)
    got_e = sim.calculate(EARNED, year).astype(float)[::2] * 100
    got_u = sim.calculate(f"uc_unearned_{M}", year).astype(float)[::2] * 100
    got_a = sim.calculate("universal_credit", year).astype(float) * 100
    bad = [
        (
            int(pay[i]),
            int(odd[i]),
            int(other[i]),
            [int(p[i]) for p in parts],
            int(whole[i]),
            int(report[i]),
            round(earned[i], 2),
            round(got_e[i], 2),
            round(award[i], 2),
            round(got_a[i], 2),
        )
        for i in range(n)
        if abs(got_e[i] - earned[i]) > 0.7
        or abs(got_u[i] - unearned[i]) > 0.3
        or abs(got_a[i] - award[i]) > 1
    ]
    assert not bad, f"RESULT bad {len(bad)} of {n}, used {used.sum()}: {bad[:5]}"
    assert used.sum() > 300 and (award > 0).sum() > 1000
