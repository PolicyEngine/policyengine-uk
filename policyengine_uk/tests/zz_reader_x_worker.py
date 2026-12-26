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
    n, files, who = 0, [], []
    seen = set()
    while e is not None and id(e) not in seen:
        seen.add(id(e))
        tb = e.__traceback__
        while tb:
            n += 1
            fr = tb.tb_frame
            c = fr.f_code
            if "/variables/" in c.co_filename or "household_subset" in c.co_filename:
                f = c.co_filename.split("/")[-1][:-3]
                sim = getattr(fr.f_locals.get("person") or fr.f_locals.get("benunit") or fr.f_locals.get("household"), "simulation", None)
                label = f"{n}:{f}@{getattr(sim, 'branch_name', '-')}" + (f"({sim.populations['person'].count})" if sim is not None else "")
                if not files or files[-1].split(":", 1)[1] != label.split(":", 1)[1]:
                    files.append(label)
                if c.co_name == "tax_without_relief_at_source":
                    ix = [int(i) for i in fr.f_locals["people"].nonzero()[0]]
                    while sim is not None and getattr(sim, "_household_subset_of", None):
                        sim, pos = sim._household_subset_of
                        ix = [int(pos["person"][i]) for i in ix]
                    who.append(str([sim.populations["person"].ids[i] for i in ix] if sim is not None else ix))
            tb = tb.tb_next
        e = e.__cause__
    lines, cur = [f"frames {n}"], ""
    for f in files:
        if len(cur) + len(f) > 330:
            lines.append(cur)
            cur = ""
        cur += " > " + f
    return "\n   ~".join(lines + [cur] + ["donors " + w[:330] for w in who])


def main(mode, out):
    from policyengine_uk import Simulation

    import zz_reader_x_draw as d

    say = lambda s: out.open("a").write(f"[{time.time() - T0:.0f}s] {s}\n")
    kind, ref, entry, nation = mode.split("-")
    reform = {"rate": RATE, "pa": PA, "none": None}[ref]
    if kind in ("pick", "land", "home", "set"):
        homes, regions = d.everyone(YEAR, 40)
        land = [i for i, (k, b) in enumerate(homes) if any(m.get("property_finance_costs") for x in b for m in x)]
        if kind == "set":
            sets = {k: (land + [0] if k == "land" else [int(i) for i in k.split(".")]) for k in nation.split("_")}
        elif kind == "home":
            sets = {"17 alone": [17], "61 alone": [61], "98 alone": [98], "17 and 61": [17, 61], "17 and 145": [17, 145]}
        elif kind == "land":
            sets = {"landlords": land + [0]}
        else:
            a, b = nation.split("_")
            sets = {nation: list(range(int(a), int(b)))}
        groups = {k: ([homes[i] for i in v], [regions[i] for i in v]) for k, v in sets.items()}
    elif kind == "small":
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
