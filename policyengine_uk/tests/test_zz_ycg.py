"""Every exact age and birthday around the limits, run-length coded, then stops on purpose."""
import datetime as dt
import numpy as np
from policyengine_uk import Simulation


def run(year, people):
    n = len(people)
    base = {"care_hours": 20, "cares_for_severely_disabled_person": True}
    s = Simulation(
        situation={
            "people": {f"p{i}": {k: {year: v} for k, v in {**base, **x}.items()} for i, x in enumerate(people)},
            "benunits": {f"b{i}": {"members": [f"p{i}"]} for i in range(n)},
            "households": {f"h{i}": {"members": [f"p{i}"], "region": {year: "SCOTLAND"}} for i in range(n)},
        }
    )
    return np.round(s.calculate("young_carer_grant", year).astype(float), 2)


def code(label, keys, values):
    out, start = [], 0
    for i in range(1, len(values) + 1):
        if i == len(values) or values[i] != values[start]:
            out.append(f"{keys[start]}..{keys[i - 1]}={values[start]:g}")
            start = i
    return f"ZZ {label}: " + " | ".join(out)


def test_zz():
    out = []
    for year in (2018, 2019, 2020, 2022, 2024, 2025, 2026):
        whole = list(range(10, 26))
        out.append(code(f"{year} whole", whole, run(year, [{"age": a} for a in whole])))
        exact = [15 + i / 365 for i in range(6 * 365)]
        out.append(code(f"{year} exact", [f"{int(a)}+{round((a - int(a)) * 365)}d" for a in exact], run(year, [{"age": a} for a in exact])))
        ref = dt.date(year, 10, 6)
        first = dt.date(year - 21, 10, 7)
        days = [first + dt.timedelta(d) for d in range(6 * 365 + 1)]
        ages = [ref.year - b.year - ((ref.month, ref.day) < (b.month, b.day)) for b in days]
        out.append(code(f"{year} born", days, run(year, [{"age": a, "date_of_birth": int(b.strftime("%Y%m%d"))} for a, b in zip(ages, days)])))
        ms = [(a, m / 10) for a in range(15, 21) for m in range(120)]
        out.append(code(f"{year} months", [f"{a}y{m}m" for a, m in ms], run(year, [{"age": a, "months_since_last_birthday": m} for a, m in ms])))
    assert False, "\n" + "\n".join(out)
