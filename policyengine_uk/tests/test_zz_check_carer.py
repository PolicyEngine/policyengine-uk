"""Throwaway check: not for the pull request."""

from fractions import Fraction as F

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
EX = "carers_allowance_weekly_earnings_above_limit"
NATIONS = ["ENGLAND", "WALES", "SCOTLAND", "NORTHERN_IRELAND"]


def household(people, year, nation="ENGLAND", benunit=None):
    return {
        "people": {n: {k: {year: v} for k, v in p.items()} for n, p in people.items()},
        "benunits": {
            "b": {"members": list(people)}
            | {k: {year: v} for k, v in (benunit or {}).items()}
        },
        "households": {"h": {"members": list(people), "country": {year: nation}}},
    }


def test_reviewers_households():
    from policyengine_core.reforms import Reform

    out = []

    def show(name, sim, year, *names):
        out.append(
            name
            + ": "
            + "; ".join(
                f"{n}={np.round(sim.calculate(n, year).astype(float), 4).tolist()}"
                for n in names
            )
        )

    class Mask(Reform):
        def apply(self):
            old = type(self.get_variable("carers_allowance_earnings"))
            new = type(
                "carers_allowance_earnings", (old,), {"defined_for": "is_female"}
            )
            self.replace_variable(new)

    man = dict(age=45, care_hours=40, gender="MALE", self_employment_income=9000)
    names = ("carers_allowance_earnings", EX, "carers_allowance")
    alone = household({"a": man}, 2024)
    try:
        show("P1 mask alone", Simulation(situation=alone, reform=Mask), 2024, *names)
        two = household({"a": man}, 2024)
        two["people"]["z"] = {
            k: {2024: v} for k, v in (man | {"gender": "FEMALE"}).items()
        }
        two["benunits"]["c"] = {"members": ["z"]}
        two["households"]["i"] = {"members": ["z"], "country": {2024: "WALES"}}
        show("P1 with woman", Simulation(situation=two, reform=Mask), 2024, *names)
    except Exception as e:
        out.append(f"mask failed {type(e)} {e}")
    head = dict(
        age=71, care_hours=40, self_employment_income=7852.52, state_pension=10000
    )
    other = dict(age=60, care_hours=40)
    show(
        "P2 couple",
        Simulation(situation=household({"a": head, "b": other}, 2024)),
        2024,
        "carers_allowance_pre_overlap",
        "carers_allowance",
    )
    show(
        "P2 reversed",
        Simulation(situation=household({"b": other, "a": head}, 2024)),
        2024,
        "carers_allowance_pre_overlap",
        "carers_allowance",
    )
    show(
        "P2 different targets",
        Simulation(
            situation=household(
                {"a": head, "b": other},
                2024,
                benunit={"partners_care_for_same_severely_disabled_person": False},
            )
        ),
        2024,
        "carers_allowance_pre_overlap",
        "carers_allowance",
    )
    pay = dict(
        age=45,
        care_hours=40,
        employment_income=10422.76,
        employee_pension_contributions=1042.28,
        personal_pension_contributions=4098.20,
    )
    show("P2 pay", Simulation(situation=household({"a": pay}, 2024)), 2024, *names)
    ex = dict(age=45, care_hours=40, self_employment_income=7852.52)
    for nation in NATIONS:
        show(
            f"body {nation}",
            Simulation(situation=household({"a": ex}, 2024, nation)),
            2024,
            *names,
        )
    # a formula result calculated first is no input, and a branch follows its own input
    sim = Simulation(situation=household({"a": ex}, 2024))
    sim.calculate("carers_allowance_earnings", 2024)
    show("annual first", sim, 2024, EX)
    b = sim.get_branch("more")
    b.set_input("self_employment_income", 2024, np.array([9000.0]))
    for n in names:
        b.delete_arrays(n) if hasattr(b, "delete_arrays") else None
    out.append(f"branch 9000: {b.calculate(EX, 2024)}")
    # an entered amount for 2023 only does not reach 2024
    s = household({"a": ex}, 2024)
    s["people"]["a"]["carers_allowance_earnings"] = {2023: 9000}
    show("entered 2023 only", Simulation(situation=s), 2024, *names)
    # entered, then a year later calculated
    sim = Simulation(situation=household({"a": ex}, 2024))
    sim.set_input("carers_allowance_earnings", 2024, np.array([7852.52]))
    show("set_input", sim, 2024, *names)
    for v in (-1.0, 0.0, 7852.0):
        sim = Simulation(situation=household({"a": ex}, 2024))
        sim.set_input("carers_allowance_earnings", 2024, np.array([v]))
        show(f"entered {v}", sim, 2024, *names)
    raise AssertionError("RESULT\nRESULT " + "\nRESULT ".join(out))


@pytest.mark.parametrize("year", [2022, 2023, 2024, 2026, 2027, 2029, 2031])
def test_weekly_excess_equals_exact_arithmetic(year):
    n = 6000
    rng = np.random.default_rng(year)
    sim0 = Simulation(situation=household({"a": dict(age=45)}, year))
    p = sim0.tax_benefit_system.parameters(f"{year}-06-01")
    limit = F(str(round(float(p.gov.dwp.carers_allowance.earnings_limit), 2)))
    days = 366 if year in (2023, 2027, 2031) else 365
    # weekly target in pence, within three pence of the limit's first excluded penny
    target = int(limit * 100) + 1 + rng.uniform(-3, 3, n)
    share = np.where(rng.random(n) < 0.2, 0, rng.random(n))
    share = np.where(rng.random(n) < 0.1, 1, share)
    taxed = year in (2024, 2026) and True
    ee = np.where(rng.random(n) < 0.5, 0, rng.integers(0, 300000, n))
    pp = np.where(rng.random(n) < 0.5, 0, rng.integers(0, 300000, n))
    pay = np.round(target * share * 52 + ee / 2).astype(int)
    pay = np.where(share == 0, 0, pay)
    profit = np.round(target * (1 - share) * days / 7 + pp / 2).astype(int)
    profit = np.where((share == 1) & (rng.random(n) < 0.5), -50000, profit)
    keep = np.ones(n, bool) if taxed else (pay <= 1240000) & (profit <= 1240000)
    pay, profit = np.where(keep, pay, 0), np.where(keep, profit, 0)
    nations = rng.integers(0, 4, n) if not taxed else rng.choice([0, 3], n)
    sim = Simulation(
        situation={
            "people": {f"p{i}": {"age": {year: 45}} for i in range(n)},
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(n)},
            "households": {
                f"h{i}": {
                    "members": [f"p{i}"],
                    "country": {year: NATIONS[nations[i]]},
                }
                for i in range(n)
            },
        }
    )
    for name, v in [
        ("employment_income", pay),
        ("self_employment_income", profit),
        ("employee_pension_contributions", ee),
        ("personal_pension_contributions", pp),
    ]:
        sim.set_input(name, year, v / 100)
    got = sim.calculate(EX, year).astype(float)
    gain = np.round(got * 100).astype(int)
    c4 = {2024: F(6, 100), 2026: F(6, 100)}.get(year, F(0))
    bad = []
    over = 0
    for i in range(n):
        P, S, E, Q = (F(int(x)) for x in (pay[i], profit[i], ee[i], pp[i]))
        S = max(S, F(0))
        pa = F(1257000)
        net = (
            P - F(1, 5) * max(F(0), P - E - pa) - F(8, 100) * max(F(0), P - pa) - E / 2
        )
        tr = S - (F(1, 5) + c4) * max(F(0), S - pa) - Q / 2
        if not taxed:
            assert P <= pa and S <= pa
        if net < 0:
            tr, net = tr + net, F(0)
        if tr < 0:
            net, tr = max(F(0), net + tr), F(0)
        tr = max(tr, F(0))
        weekly = net / 52 + tr * 7 / days
        want = max(0, int(weekly) - int(limit * 100))
        over += want > 0
        if want != gain[i]:
            bad.append(
                (int(P), int(S), int(E), int(Q), want, int(gain[i]), float(weekly))
            )
    print(year, over)
    assert not bad and 0.2 < over / n < 0.8, (
        f"RESULT {year} bad {len(bad)} over {over} limit {limit}: {bad[:6]}"
    )
