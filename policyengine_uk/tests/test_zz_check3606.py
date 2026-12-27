import numpy as np
import pytest
from policyengine_uk import Simulation

R, A, FULL = 86.45, 10.40, 241.30


def run(rows):
    P, B, H = {}, {}, {}
    for i, (country, x) in enumerate(rows):
        p = dict(age=72, care_hours=40, would_claim_carers_allowance=True,
                 carer_additional_people_count=1, state_pension=0, esa_contrib=0)
        p.update(x)
        P[f"p{i}"] = {k: {2026: v} for k, v in p.items()}
        B[f"b{i}"] = dict(members=[f"p{i}"])
        H[f"h{i}"] = dict(members=[f"p{i}"], country={2026: country})
    s = Simulation(situation=dict(people=P, benunits=B, households=H))
    return [np.array(s.calculate(v, 2026), dtype=float) for v in
            ("carer_additional_person_payment", "carer_support_payment")]


def test_table():
    rng = np.random.default_rng(27)
    rows, meta = [], []

    def add(kind, law, country="SCOTLAND", **x):
        rows.append((country, x)); meta.append((kind, law))

    g = lambda a: dict(carer_support_payment_pre_overlap=a * R)
    # single homes
    add("ONE 13 weeks to the year's end, pension 241.30 from the 2nd, paid entered", A, state_pension=12 * FULL, carer_support_payment=R, **g(13))
    add("ONE same, pension 230.25", A, state_pension=12 * 230.25, carer_support_payment=R, **g(13))
    add("ONE same, pension 86.45", A, state_pension=12 * R, carer_support_payment=R, **g(13))
    add("ONE 13 weeks, steady all year with the same total", 13 * A, state_pension=12 * FULL, carer_support_payment=13 * (R - 12 * FULL / 52), **g(13))
    add("ONE 26 weeks to the end, 241.30 from the 2nd", A, state_pension=25 * FULL, carer_support_payment=R, **g(26))
    add("ONE 20 weeks to the end, 216.46 from the 3rd", 2 * A, state_pension=18 * 216.46, carer_support_payment=2 * R, **g(20))
    add("ONE 13 weeks at the start, 241.30 from the 2nd to year's end", A, state_pension=51 * FULL, carer_support_payment=R, **g(13))
    add("ONE mover, 1 week, then 34 weeks at 128.44", A, "ENGLAND", state_pension=34 * 128.44, carer_support_payment=R)
    add("ONE mover, 35 weeks beside a steady 83.98", 35 * A, "ENGLAND", state_pension=52 * 83.98, carer_support_payment=35 * (R - 83.98))
    add("ONE 13 weeks, second person's care in the last week", A, age=40, **g(13))
    for entered in (True, False):
        e = "paid entered" if entered else "paid left out"
        for _ in range(150):
            a = int(rng.integers(2, 52)); s = int(rng.integers(0, a)); k = a - s
            pay = lambda v: dict(carer_support_payment=v) if entered else {}
            w = round(float(rng.uniform(R, FULL)), 2)
            add(f"award to year's end, pension 86.45-241.30 starts inside, {e}", s * A, state_pension=k * w, **pay(s * R), **g(a))
            add(f"award to year's end, pension 241.30 starts inside, {e}", s * A, state_pension=k * FULL, **pay(s * R), **g(a))
            add(f"award from the start, pension 86.45-241.30 to year's end, {e}", s * A, state_pension=(52 - s) * w, **pay(s * R), **g(a))
            lo = round(float(rng.uniform(1, 86.4)), 2)
            add(f"steady low pension all year, {e}", a * A, state_pension=52 * lo, **pay(a * (R - lo)), **g(a))
            add(f"low pension starts inside, {e}", a * A, state_pension=k * lo, **pay(a * R - k * lo), **g(a))
            m = int(rng.integers(a, 53))
            add(f"low pension began before the award, {e}", a * A, state_pension=m * lo, **pay(a * (R - lo)), **g(a))
    pay, csp = np.zeros(len(rows)), np.zeros(len(rows))
    for has in (True, False):  # entries of one home change the others' defaults
        idx = [i for i, (_, x) in enumerate(rows) if ("carer_support_payment" in x) == has]
        a, b = run([rows[i] for i in idx])
        pay[idx], csp[idx] = a, b
    out, kinds = [], {}
    for (k, law), x, c in zip(meta, pay, csp):
        if k.startswith("ONE"):
            out.append(f"{k}: now {x:.2f} law {law:.2f} (CSP {c:.2f})"); continue
        r = kinds.setdefault(k, dict(right=0, nearer=0, same=0, further=0, worst=0.0))
        err = abs(x - law)
        key = "right" if err < 0.011 else "nearer" if err < law - 0.01 else "same" if err <= law + 0.01 else "further"
        r[key] += 1
        if key == "further":
            r["worst"] = round(max(r["worst"], err), 2)
    pytest.fail("TABLE\n" + "\n".join(out) + "\n" + "\n".join(f"{k}: {v}" for k, v in kinds.items()))
