import hashlib

import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.zz_c4089_homes import draw, situation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")
SIZE, YEARS = 24, [2015, 2018, 2021, 2022, 2023, 2024, 2025, 2027]
NAMES = ["working_tax_credit", "child_tax_credit", "universal_credit", "housing_benefit", "pension_credit"]
CODE = {0: ".", 3231.78: "a", 3456.55: "a", 5574.18: "f", 5956.80: "f"}


def digest(x, n=3):
    return hashlib.sha256(repr(x).encode()).hexdigest()[:n]


def values(families, year, sim):
    cols = [[round(float(x), 2) for x in sim.calculate(n, year)] for n in NAMES]
    net = [round(float(x), 2) for x in sim.calculate("household_net_income", year)]
    return list(zip(*cols)), net


def line(label, rows, nets):
    code = "".join(CODE.get(round(v[0], 2), "?") for v in rows)
    return f"{label} {code} {digest(nets, 8)} {''.join(digest(v[1:]) for v in rows)}"


@pytest.mark.parametrize("group", range(16))
def test_alone(group):
    """Each family in a simulation of its own, beside the law's answer."""
    out = []
    families = [draw(group * SIZE + i) for i in range(SIZE)]
    sims = [Simulation(situation=situation([f])) for f in families]
    for year in (2023, 2024):
        rows, nets = [], []
        for f, sim in zip(families, sims):
            got, net = values([f], year, sim)
            rows += got
            nets += net
        out.append(line(f"alone{year}", rows, nets))
    raise AssertionError("\n" + f"DIAG {group} " + " | ".join(out))


@pytest.mark.parametrize("group", range(16))
def test_mixed(group):
    """All the families in one simulation, two in a home."""
    sim = Simulation(situation=situation([draw(group * SIZE + i) for i in range(SIZE)]))
    out = []
    for year in YEARS:
        out.append(line(f"mixed{year}", *values(None, year, sim)))
    lines = [" | ".join(out[i : i + 3]) for i in range(0, len(out), 3)]
    raise AssertionError("\n" + "\n".join(f"DIAG {group} {x}" for x in lines))
