"""Throwaway reading aid: prints tables, compares nothing. Not for merging."""

import base64
import json
import random
import time
import zlib

import numpy as np
import pandas as pd
import pytest

from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKMultiYearDataset, UKSingleYearDataset

ADD = "additional_residential_property_purchased"
NON = "non_residential_property_purchased"
FLAG = "property_purchased"
GROSS = "lifetime_isa_withdrawals"
HOME = "lifetime_isa_withdrawals_towards_first_home"
PRICE = "main_residential_property_purchased"
SDLT = "stamp_duty_land_tax"
ISA = "lifetime_isa_withdrawal_charge"
TAXES = [SDLT, "land_and_buildings_transaction_tax", "land_transaction_tax"]
VALUES = {FLAG: True, ADD: 300_000, NON: 400_000, GROSS: 10_000, HOME: 10_000}
OTHER = {FLAG: True, ADD: 200_000, NON: 300_000, GROSS: 4_000, HOME: 4_000}


START = time.time()


def show(tag, data):
    data["seconds"] = round(time.time() - START)
    blob = base64.b85encode(
        zlib.compress(json.dumps(data, separators=(",", ":")).encode(), 9)
    ).decode()
    n = 370
    lines = [blob[i : i + n] for i in range(0, len(blob), n)]
    text = "\n".join(f"ZZ {tag} {i} {len(lines)} {x}" for i, x in enumerate(lines))
    pytest.fail("\n" + text, pytrace=False)


def attempt(f):
    if time.time() - START > 960:
        return "SKIP"
    try:
        return f()
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:110]}"


def homes(rows, years=range(2012, 2032), region="LONDON", axes=None):
    """One adult in each home; a row's inputs go to the person or the home."""
    people, units, houses = {}, {}, {}
    for i, row in enumerate(rows):
        person = {"age": {y: 40 for y in years}}
        house = {
            "members": [f"p{i}"],
            "region": {2012: row.get("region", region)},
            "rent": {2012: 0},
            "main_residence_value": {2012: row.get("value", 300_000)},
        }
        for k, v in row.items():
            if k in ("region", "value"):
                continue
            (person if "isa" in k or k == "age" else house)[k] = v
        people[f"p{i}"] = person
        units[f"b{i}"] = {"members": [f"p{i}"]}
        houses[f"h{i}"] = house
    out = {"people": people, "benunits": units, "households": houses}
    if axes:
        out["axes"] = axes
    return out


def read(sim, name, years):
    if name in (GROSS, HOME):
        return [np.round(sim.calculate(ISA, y).astype(float), 2).tolist() for y in years]
    return [
        np.round(sum(sim.calculate(t, y).astype(float) for t in TAXES), 2).tolist()
        for y in years
    ]


PAIR = [
    None, "2025", "2026", "2027", "year:2025:3", "year:2026:3", "2026-01",
    "2026-06", "2027-02", "year:2026-04:2",
]  # fmt: skip


def entry(form, value):
    return {} if form is None else {form: value}


@pytest.mark.parametrize("name", [ADD, GROSS])
def test_two_homes(name):
    years = range(2024, 2030)
    table = {}
    for a in PAIR:
        for b in PAIR:
            rows = [{name: entry(a, VALUES[name])}, {name: entry(b, OTHER[name])}]
            table[f"{a}|{b}"] = attempt(
                lambda: read(Simulation(situation=homes(rows)), name, years)
            )
    show(f"pairs-{'add' if name == ADD else 'isa'}", table)


def test_one_home_two_entries():
    years = range(2024, 2030)
    table = {}
    for a in PAIR[1:]:
        for b in PAIR[1:]:
            if a == b:
                continue
            row = {ADD: {a: 300_000, b: 200_000}}
            table[f"{a}|{b}"] = attempt(
                lambda: [x[0] for x in read(Simulation(situation=homes([row])), ADD, years)]
            )

            def edit():
                sim = Simulation(situation=homes([{ADD: {a: 300_000}}]))
                sim.calculate(SDLT, 2027)
                sim.set_input(ADD, b, [200_000])
                return [x[0] for x in read(sim, ADD, years)]

            if "2026-06" in (a, b) or "year:2026-04:2" in (a, b):
                table[f"edit {a}|{b}"] = attempt(edit)
    show("own", table)


def test_drawn_mixed_homes():
    """Two or three homes, each with entries of its own kind, year and length."""
    rng = random.Random(3512)
    years = range(2023, 2031)
    table = {}
    for n in range(45):
        rows = []
        for _ in range(rng.choice([2, 3])):
            row = {
                "region": rng.choice(["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND"]),
                "value": rng.choice([0, 125_000, 250_000, 300_000, 1_500_000]),
            }
            for name in rng.sample(list(VALUES), rng.choice([0, 1, 1, 2])):
                forms = rng.sample(PAIR[1:], rng.choice([1, 1, 2]))
                price = rng.choice([40_000, 200_000, 300_000, 925_000])
                row[name] = {
                    f: (rng.random() < 0.8) if name == FLAG
                    else (rng.choice([0, 1_000, 10_000]) if name in (GROSS, HOME) else price)
                    for f in forms
                }  # fmt: skip
            rows.append(row)

        def run():
            sim = Simulation(situation=homes(rows))
            return [
                [a, b]
                for a, b in zip(read(sim, ADD, years), read(sim, GROSS, years))
            ]

        def alone():
            out = []
            for row in rows:
                sim = Simulation(situation=homes([row]))
                out.append(
                    [[a[0], b[0]] for a, b in zip(read(sim, ADD, years), read(sim, GROSS, years))]
                )
            return out

        table[n] = [rows, attempt(run), attempt(alone)]
    show("mixed", table)
