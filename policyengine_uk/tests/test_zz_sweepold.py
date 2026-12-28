import os
from collections import Counter
import pytest
from zz_trees import run_trees


def test_sweep(tmp_path):
    os.environ["ZZ_YEARS"] = "2010,2017"
    r = run_trees("zz_sweep.py", tmp_path)
    lines, stop = [], lambda x: isinstance(x, str)
    for name, homes in r.items():
        why = Counter((k.split("|")[1], x) for v in homes.values() for k, x in v.items() if stop(x))
        lines.append(f"{name} why {dict(why)}")
    for name in ("head", "new"):
        new = Counter()
        for home, values in r["main"].items():
            for key, x in values.items():
                y = r[name][home].get(key, "gone"); v, year = key.split("|")
                if stop(y) and not stop(x): new[v, year, home.split("|")[1], y] += 1
        lines.append(f"## {name} new stops {sum(new.values())}")
        lines += [f"{n} {k}" for k, n in sorted(new.items())][:60]
    v = "council_tax_reduction_individual_non_dep_deduction"
    lines += [f"{t} {y} {r[t]['MERTON|two adults'][f'{v}|{y}']} {r[t]['CITY_OF_EDINBURGH|two adults'][f'{v}|{y}']}" for t in ("main", "new") for y in range(2010, 2016)]
    pytest.fail("\n".join(lines), pytrace=False)
