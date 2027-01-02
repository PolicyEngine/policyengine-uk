import copy, warnings
import numpy as np, pytest
from policyengine_uk import Simulation
from policyengine_uk.tests.zz_reader_gen import homes

warnings.simplefilter("ignore")
pytestmark = [pytest.mark.usefixtures("cloned_uk_tax_benefit_system"), pytest.mark.filterwarnings("ignore")]


def build(hs, year, **options):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, h in enumerate(hs):
        names = [f"p{i}_{j}" for j in range(len(h["people"]))]
        s["people"].update(zip(names, copy.deepcopy(h["people"])))
        s["benunits"][f"b{i}"] = {"members": names}
        s["households"][f"h{i}"] = {"members": names, "country": {year: h.get("nation", "ENGLAND")}}
    return Simulation(situation=s, **options)


def get(hs, year, name="state_pension", **options):
    try:
        return [float(x) for x in build(hs, year, **options).calculate(name, year)]
    except Exception as e:
        return f"STOP {type(e).__name__} {str(e)[:110]}"


def show(tag, items, width=370):
    lines, line = [], ""
    for item in items:
        if len(line) + len(item) > width:
            lines.append(line); line = ""
        line += item + ","
    lines.append(line)
    return [f"DIAG {tag}.{i} {x}" for i, x in enumerate(lines)]


def pence(hs, got):
    if isinstance(got, str):
        return ["X" for h in hs for _ in h["people"]], got
    law = [b["law"] for h in hs for b in h["truth"]]
    return [str(round((a - b) * 100)) for a, b in zip(got, law)], None


SETS = [(1, 2025, False), (2, 2026, False), (3, 2026, False), (4, 2024, False), (5, 2021, False),
        (6, 2017, False), (7, 2015, False), (8, 2026, True), (9, 2024, True)]


@pytest.mark.parametrize("seed,year,fixed", SETS)
def test_drawn(seed, year, fixed):
    hs = homes(seed, 60, year, fixed)
    alone, stops = [], []
    for k, h in enumerate(hs):
        p, stop = pence([h], get([h], year))
        alone += p
        if stop:
            stops.append(f"[{k}:{stop}]")
    out = show(f"A{seed}", alone)
    for tag, order in (("T", 1), ("R", -1)):
        batch = hs[::order]
        p, stop = pence(batch, get(batch, year))
        if stop:
            out.append(f"DIAG {tag}{seed} ALL {stop}")
            continue
        if order < 0:   # back into the first order, home by home
            groups, at = [], 0
            for h in batch:
                groups.append(p[at:at + len(h["people"])]); at += len(h["people"])
            p = [x for g in groups[::-1] for x in g]
        out += show(f"{tag}{seed}diff", [f"{i}:{a}/{b}" for i, (a, b) in enumerate(zip(alone, p)) if a != b and not (a != "X" and b != "X" and abs(int(a) - int(b)) < 3)])
    if stops:
        out += show(f"S{seed}", stops)
    if seed in (2, 4):
        net = get(hs, year, "household_net_income")
        out.append(f"DIAG N{seed} " + (net if isinstance(net, str) else f"ok {sum(net):.2f}"))
    raise AssertionError("\n".join(out))
