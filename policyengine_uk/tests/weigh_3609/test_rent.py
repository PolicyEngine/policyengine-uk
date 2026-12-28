"""Tenants and shared owners: Housing Benefit, Council Tax Reduction and net income
with and without the housing costs. Pairs of runs of one home."""

import random
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import made_up_homes as homes  # noqa: E402
from test_draw import CHANGED, YEARS  # noqa: E402

from policyengine_uk import Simulation  # noqa: E402

COUNT = 300
NAMES = (
    "guarantee_credit", "savings_credit", "housing_benefit",
    "council_tax_reduction", "household_net_income",
)  # fmt: skip


def draw(year):
    rng = random.Random(2_000_000 + year)
    drawn = []
    for _ in range(COUNT):
        home = homes.draw_home(rng, year)
        size = len(home["ages"])
        top = (homes.ALLOWANCE.get(year, 12570) - 150) / 52
        guarantee = homes.GUARANTEE[min(year, 2026)][size - 1]
        home["pensions"] = [
            round(min(top, rng.uniform(0.6, 1.3) * guarantee / size), 2)
            for _ in range(size)
        ]
        home["rent"] = rng.randint(80, 220)
        if rng.random() < 0.5:
            home["families"] = []
        savings = rng.choices(
            [0, rng.uniform(500, 9500), rng.uniform(10500, 15500), rng.uniform(16500, 30000)],
            [50, 25, 12, 13],
        )[0]
        home["more"] = {"savings": round(savings)}
        drawn.append(home)
    return drawn


def run(drawn, year, enter):
    tables, first = homes.tables(drawn, enter)
    sim = Simulation(
        situation={
            entity: {
                n: {k: v if k == "members" else {year: v} for k, v in r.items()}
                for n, r in table.items()
            }
            for entity, table in tables.items()
        }
    )
    out = {}
    for name in NAMES:
        values = np.asarray(sim.calculate(name, year), float)
        out[name] = values if len(values) == len(drawn) else values[first]
    return out


@pytest.mark.parametrize("year", YEARS)
def test_rent(year):
    if not CHANGED:
        pytest.skip("needs the change")
    drawn = draw(year)
    a, b = run(drawn, year, False), run(drawn, year, True)
    d = {name: b[name] - a[name] for name in NAMES}
    net, hb = d["household_net_income"], d["housing_benefit"]
    pc = d["guarantee_credit"] + d["savings_credit"]
    rich = np.array([h["more"]["savings"] > 16000 for h in drawn])
    saver = np.array([h["more"]["savings"] > 10000 for h in drawn])
    joint = np.array([bool(h["families"]) for h in drawn])
    lines = [
        f"RENT {year}: {COUNT} homes; PC up {(pc > 1).sum()} down {(pc < -1).sum()}; "
        f"HB up {(hb > 1).sum()} down {(hb < -1).sum()} (savings to 16,000: "
        f"{((hb < -1) & ~rich).sum()}, largest {(hb * ~rich).min():.0f}); net up "
        f"{(net > 1).sum()} down {(net < -1).sum()} (savings to 16,000: "
        f"{((net < -1) & ~rich).sum()}) largest {net.min():.0f}; with savings over "
        f"16,000: {rich.sum()} homes; net down with savings under 10,000: "
        f"{((net < -1) & ~saver).sum()}, with no other adult: "
        f"{((net < -1) & ~joint).sum()}"
    ]
    for i in np.argsort(net)[:2]:
        if net[i] < -1:
            h = drawn[i]
            lines.append(
                f"  FALL ages {h['ages']} pensions {h['pensions']} rent {h['rent']} costs "
                f"{h['costs']} CT {h['council_tax']} {h['region']} savings "
                f"{h['more']['savings']} others "
                f"{[f['kind'] for f in h['families']]} "
                + " ".join(f"{n[:9]} {a[n][i]:.0f}>{b[n][i]:.0f}" for n in NAMES)
            )
    Path(f"/tmp/weigh_3609/rent{year}.txt").write_text("\n".join(lines))


def plain(age, year, rent, costs, savings, pension=200, tax=1800, **more):
    return year, dict(
        region="LONDON", ages=[age], pensions=[pension], before=True, attendance=False,
        rent=rent, families=more.get("families", []), costs=costs, council_tax=tax,
        more={"savings": savings, "tenure_type": "RENT_FROM_COUNCIL"},
    )  # fmt: skip


def adult(age, wage=0, hours=0, course="university"):
    return dict(
        kind="x", people=[homes.person(age, wage, hours, course)], couple=False,
        child_benefit=False,
    )  # fmt: skip


REVIEW = {
    "a 2016 two students": plain(78, 2016, 150, 44, 0, families=[adult(39), adult(22, 700, 35)]),
    "b 2021 savings 17,000": plain(78, 2021, 150, 20, 17000, families=[adult(25)]),
    "b pension 190": plain(78, 2021, 150, 20, 17000, 190, families=[adult(25)]),
    "b savings entered as the owner's own": (
        2021,
        {
            **plain(78, 2021, 150, 20, 17000, families=[adult(25)])[1],
            "unit_more": {"benunit_reported_capital": 17000},
        },
    ),
    "b savings entered as half the owner's": (
        2021,
        {
            **plain(78, 2021, 150, 20, 17000, families=[adult(25)])[1],
            "unit_more": {"benunit_reported_capital": 8500},
        },
    ),
    "b alone": plain(78, 2021, 150, 20, 17000),
    "b savings 15,900": plain(78, 2021, 150, 20, 15900, families=[adult(25)]),
    "b savings 9,000": plain(78, 2021, 150, 20, 9000, families=[adult(25)]),
    "b savings 32,500": plain(78, 2021, 150, 20, 32500, families=[adult(25)]),
}


@pytest.mark.parametrize("name", REVIEW)
def test_review(name):
    if not CHANGED:
        pytest.skip("needs the change")
    year, home = REVIEW[name]
    a, b = run([home], year, False), run([home], year, True)
    Path(f"/tmp/weigh_3609/review{list(REVIEW).index(name)}.txt").write_text(
        f"REVIEW {name}: "
        + " ".join(f"{n} {a[n][0]:.2f}>{b[n][0]:.2f}" for n in NAMES)
    )
