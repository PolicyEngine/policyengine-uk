"""Throwaway: which homes stop with an error? Not for merging."""

import sys
import time
from pathlib import Path

T0 = time.time()


def small():
    D = dict(gift_aid=1000.0, personal_pension_contributions=1000.0)
    L = dict(property_income=900.0, property_finance_costs=2000.0)
    W = dict(age=45, employment_income=13000.0)
    P = dict(age=72, employment_income=6000.0, private_pension_income=6000.0)
    return {
        "single worker": ([dict(W, **D)], False),
        "couple": ([dict(W, **D), dict(age=44, employment_income=5000.0)], True),
        "couple landlord": ([dict(W, **D, **L), dict(age=44, employment_income=5000.0)], True),
        "single landlord": ([dict(W, **D, **L)], False),
        "single pensioner": ([dict(P, **D)], False),
        "pensioners": ([dict(P, **D), dict(age=70, private_pension_income=4000.0)], True),
        "pensioners landlord": ([dict(P, **D, **L), dict(age=70, private_pension_income=4000.0)], True),
        "couple, no gift": ([dict(W, personal_pension_contributions=1000.0, **L), dict(age=44, employment_income=5000.0)], True),
    }


def main(mode, out):
    from policyengine_uk import Simulation

    say = lambda s: out.open("a").write(f"[{time.time() - T0:.0f}s] {s}\n")

    def err(situation, entry, year, reform=None):
        s = Simulation(situation=situation, reform=reform)
        try:
            return None, [round(float(x), 2) for x in s.calculate(entry, year)][:4]
        except BaseException as e:  # noqa: BLE001
            return f"{type(e).__name__}: {' '.join(str(e).split())[:110]}", None

    if mode.startswith("small"):
        _, year, entry = mode.split("-")
        year = int(year)
        for name, (members, married) in small().items():
            ppl = {f"p{i}": {k: {year: v} for k, v in m.items()} for i, m in enumerate(members)}
            sit = dict(people=ppl, benunits={"b": {"members": list(ppl), "is_married": {year: married}}}, households={"h": {"members": list(ppl), "region": {year: "LONDON"}}})
            say(f"{mode} {name}: {err(sit, entry, year)}")
        return
    import zz_reader_x_draw as d

    year = 2026
    homes, regions = d.everyone(year, 40)
    reform = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2027-12-31": 0.25}} if mode == "draw-reform" else None
    idx = list(range(len(homes)))
    bad = lambda ix: err(d.situation([homes[i] for i in ix], year, [regions[i] for i in ix]), "income_tax", year, reform)[0]
    e = bad(idx)
    say(f"{mode} all {len(idx)} homes: {e}")
    while e and len(idx) > 1:
        half = len(idx) // 2
        for part in (idx[:half], idx[half:]):
            e2 = bad(part)
            say(f"{mode} {len(part)} homes: {str(e2)[:60]}")
            if e2:
                idx = part
                break
        else:
            break
    if e:
        for i in idx[:3]:
            say(f"{mode} left {len(idx)}: {regions[i]} {homes[i][0]} " + str([[{k: v for k, v in m.items() if v} for m in b] for b in homes[i][1]])[:600])


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main(sys.argv[1], Path(sys.argv[2]))
