"""Throwaway comparison with the 52-week method. Not for merging."""

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_carers_allowance_earnings_taper import reformed

W = "carers_allowance_weekly_earnings_above_limit"
N = 1500


def build(year, seed, couples):
    rng = np.random.default_rng(seed)
    limit = {2023: 139, 2024: 151, 2026: 204, 2030: 228, 2031: 234}[year]
    people, units, homes = {}, {}, {}
    for i in range(N):
        members = []
        for j in range(2 if couples else 1):
            name = f"p{i}_{j}"
            age = int(rng.choice([30, 45, 60, 66, 68, 71, 80]))
            kind = rng.integers(0, 4)
            near = limit * 52 * rng.uniform(0.995, 1.012)
            profit = [0, near, near * 0.5, rng.uniform(0, 16000)][kind]
            pay = [0, 0, near * 0.5, 0][kind]
            pension = float(rng.choice([0, 0, 2000, 4400, 10000])) if age >= 67 else 0
            people[name] = {
                "age": {year: age},
                "care_hours": {year: 40},
                "self_employment_income": {year: round(float(profit), 2)},
                "employment_income": {year: round(float(pay), 2)},
                "state_pension": {year: pension},
                "carers_allowance_reported": {year: float(rng.choice([0, 0, 100]))},
            }
            members.append(name)
        units[f"b{i}"] = {"members": members}
        if couples:
            units[f"b{i}"]["partners_care_for_same_severely_disabled_person"] = {
                year: bool(rng.random() < 0.8)
            }
        homes[f"h{i}"] = {
            "members": members,
            "region": {year: ["NORTH_WEST", "WALES", "NORTHERN_IRELAND"][i % 3]},
            "council_tax": {year: 1500},
            "rent": {year: 6000},
        }
    return {"people": people, "benunits": units, "households": homes}


@pytest.mark.parametrize("couples", [False, True])
@pytest.mark.parametrize("year", [2023, 2024, 2026, 2030, 2031])
def test_draws(year, couples):
    situation = build(year, year, couples)
    k = 2 if couples else 1
    old = Simulation(
        situation=situation,
        reform=reformed("carers_allowance_earnings", lambda x: x),
    )
    new = Simulation(situation=situation)

    def get(sim, name):
        return sim.calculate(name, year).astype(float).reshape(-1, k)

    out = []
    a, b = get(old, "carers_allowance"), get(new, "carers_allowance")
    pa, pb = (get(s, "carers_allowance_pre_overlap") for s in (old, new))
    wa, wb = get(old, W), get(new, W)
    profit = get(new, "self_employment_income")
    sp = get(new, "state_pension")
    assert (wb <= wa + 1e-6).all()
    assert (wb[profit == 0] == wa[profit == 0]).all()
    ca = get(old, "carers_allowance_earnings"), get(new, "carers_allowance_earnings")
    assert (ca[0] == ca[1]).all()
    loss = b.sum(1) < a.sum(1) - 0.01
    gain = b.sum(1) > a.sum(1) + 0.01
    person_loss = b < a - 0.01
    if couples:
        same = new.calculate(
            "partners_care_for_same_severely_disabled_person", year
        ).astype(bool)
        taken = (pa.argmax(1) != pb.argmax(1)) & (pa.sum(1) > 0) & (pb.sum(1) > 0)
        newp = pb.argmax(1)
        r = np.arange(len(newp))
        explained = same & taken & (profit[r, newp] > 0) & (sp[r, newp] > 0)
        out.append(f"unexplained losses {int((loss & ~explained).sum())}")
        out.append(f"person losses in different-target {int(person_loss[~same].sum())}")
        head_took = int((loss & (newp == 0)).sum())
        out.append(f"loss to index0 {head_took} to index1 {int((loss & (newp == 1)).sum())}")
        for i in np.flatnonzero(loss)[:3]:
            out.append(f"ex {pa[i]} {pb[i]} {a[i]} {b[i]} sp {sp[i]} profit {profit[i]}")
    else:
        assert not loss.any()
    out.append(f"loss {int(loss.sum())} gain {int(gain.sum())} of {len(a)}")
    net_a = old.calculate("household_net_income", year).astype(float)
    net_b = new.calculate("household_net_income", year).astype(float)
    d = net_b - net_a
    worse = d < -0.05
    out.append(f"net income lower {int(worse.sum())}, of them CA not lower {int((worse & ~loss).sum())}, min {d.min():.2f}")
    for i in np.flatnonzero(worse & ~loss)[:3]:
        out.append(f"net ex {d[i]:.2f} {a[i]} {b[i]} profit {profit[i]} sp {sp[i]}")
    raise AssertionError(f"RESULT {year} {couples}: " + " | ".join(out))


@pytest.mark.parametrize("year", [2024, 2026])
def test_pay_alone_with_both_contributions(year):
    rng = np.random.default_rng(1)
    n = 40000
    limit = {2024: 151, 2026: 204}[year]
    # Net earnings a few half-pennies either side of a penny over the limit.
    net = round((limit + 0.01) * 5200) + rng.integers(-3, 4, n)
    e, p = rng.integers(100, 300000, n), rng.integers(100, 600000, n)
    p += (e + p) % 2
    pay = net + (e + p) // 2
    one = {"a": {"age": {year: 45}, "care_hours": {year: 40}}}
    res = []
    for reform in (reformed("carers_allowance_earnings", lambda x: x), None):
        sim = Simulation(
            situation={
                "people": {f"p{i}": dict(one["a"]) for i in range(n)},
                "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(n)},
                "households": {f"h{i}": {"members": [f"p{i}"]} for i in range(n)},
            },
            reform=reform,
        )
        sim.set_input("employment_income", year, pay / 100)
        sim.set_input("employee_pension_contributions", year, e / 100)
        sim.set_input("personal_pension_contributions", year, p / 100)
        res.append(sim.calculate(W, year).astype(float))
        taxed = sim.calculate("ni_class_1_employee", year) > 0
    exact = np.maximum(0, net // 52 / 100 - limit)
    old, new = res
    raise AssertionError(
        f"RESULT pay {year}: higher {int((new > old + 1e-3).sum())} lower "
        f"{int((new < old - 1e-3).sum())}; no-tax rows {int((~taxed).sum())}, "
        f"new differs from exact there {int((np.abs(new - exact)[~taxed] > 1e-3).sum())}, "
        f"old {int((np.abs(old - exact)[~taxed] > 1e-3).sum())}"
    )
