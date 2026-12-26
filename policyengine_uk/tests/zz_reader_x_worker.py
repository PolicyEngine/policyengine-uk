"""Throwaway: where does the nesting go too deep? Not for merging."""

import collections
import sys
import time
from pathlib import Path

T0 = time.time()
YEAR = 2026
RATE = {"gov.hmrc.income_tax.rates.uk[0].rate": {"2026-01-01.2027-12-31": 0.25}}
PA = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026-01-01.2027-12-31": 13000}}


def trace(e):
    n, files = 0, []
    while e is not None:
        tb = e.__traceback__
        while tb:
            n += 1
            c = tb.tb_frame.f_code
            if "/variables/" in c.co_filename or "household_subset" in c.co_filename:
                f = c.co_filename.split("/")[-1][:-3]
                if not files or files[-1] != f:
                    files.append(f)
            tb = tb.tb_next
        e = e.__cause__ or e.__context__
    return f"frames {n}: " + " > ".join(files)[:1800]


def main(mode, out):
    from policyengine_uk import Simulation

    import zz_reader_x_draw as d

    say = lambda s: out.open("a").write(f"[{time.time() - T0:.0f}s] {s}\n")
    kind, ref, entry, nation = mode.split("-")
    reform = {"rate": RATE, "pa": PA, "none": None}[ref]
    if kind == "small":
        D = dict(gift_aid=3000.0, personal_pension_contributions=1000.0)
        L = dict(property_income=900.0, property_finance_costs=200.0)
        W = dict(age=45, employment_income=13000.0)
        P = dict(age=72, employment_income=6000.0, private_pension_income=6000.0)
        S = dict(age=44, employment_income=5000.0)
        groups = {
            "worker": [("single", [[dict(W, **D)]])],
            "couple": [("married", [[dict(W, **D), S]])],
            "couple landlord": [("married", [[dict(W, **D, **L), S]])],
            "pensioner": [("pensioner", [[dict(P, **D)]])],
            "pensioner landlord": [("pensioner", [[dict(P, **D, **L)]])],
            "pensioners landlord": [("pensioners", [[dict(P, **D, **L), dict(age=70, private_pension_income=4000.0)]])],
            "mixed: pensioners landlord + single": [("pensioners", [[dict(P, **D, **L), dict(age=70, private_pension_income=4000.0)]]), ("single", [[dict(W)]])],
            "mixed: couple landlord + single": [("married", [[dict(W, **D, **L), S]]), ("single", [[dict(W)]])],
        }
        groups = {k: (v, ["LONDON"] * len(v)) for k, v in groups.items()}
    else:
        homes, regions = d.everyone(YEAR, 40)
        r = int(nation)
        size = 40 if kind == "forty" else 160 if kind == "all" else 8
        part = range(0, 160) if kind == "all" else range(40 * r, 40 * r + 40)
        part = list(part)
        groups = {f"{regions[part[i]]} {i}-{i + size}": ([homes[j] for j in part[i : i + size]], [regions[j] for j in part[i : i + size]]) for i in range(0, len(part), size)}
    for name, (homes, regions) in groups.items():
        t = time.time()
        s = Simulation(situation=d.situation(homes, YEAR, regions), reform=reform)
        try:
            v = [round(float(x), 2) for x in s.calculate(entry, YEAR)][:4]
            say(f"{mode} {name}: OK {v} in {time.time() - t:.0f}s")
        except BaseException as e:  # noqa: BLE001
            say(f"{mode} {name}: {type(e).__name__} {' '.join(str(e).split())[:90]} in {time.time() - t:.0f}s; {trace(e)}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    main(sys.argv[1], Path(sys.argv[2]))
