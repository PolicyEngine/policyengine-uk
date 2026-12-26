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


def test_rate_changes():
    """Dated entries in years whose rates change after 30 April."""
    first = {"main_residential_property_purchased_is_first_home": {2012: True}}
    cases = {
        "main 300k Sep 2020 London law 0": (FLAG, {FLAG: {"2020-09": True}}),
        "main 240k Nov 2022 London law 0": (FLAG, {FLAG: {"2022-11": True}, "value": 240_000}),
        "main 240k Sep 2020 Scotland law 0": (FLAG, {FLAG: {"2020-09": True}, "value": 240_000, "region": "SCOTLAND"}),
        "main 240k Sep 2020 Wales law 0": (FLAG, {FLAG: {"2020-09": True}, "value": 240_000, "region": "WALES"}),
        "main 220k Nov 2022 Wales law 0": (FLAG, {FLAG: {"2022-11": True}, "value": 220_000, "region": "WALES"}),
        "main 126k Feb 2015 London law 20": (FLAG, {FLAG: {"2015-02": True}, "value": 126_000}),
        "first 300k Feb 2018 London law 0": (FLAG, {FLAG: {"2018-02": True}, **first}),
        "first 400k Nov 2022 London law 0": (FLAG, {FLAG: {"2022-11": True}, "value": 400_000, **first}),
        "add 300k Feb 2025 London law 17500": (ADD, {ADD: {"2025-02": 300_000}}),
        "add 300k Sep 2020 London law 9000": (ADD, {ADD: {"2020-09": 300_000}}),
        "main 126k Feb 2016 London law 20": (FLAG, {FLAG: {"2016-02": True}, "value": 126_000}),
        "price 300k Jun 2026": (ADD, {PRICE: {"2026-06": 300_000}}),
        "price 300k 2026": (ADD, {PRICE: {"2026": 300_000}}),
        "isa 10k 3 Apr 2026": (GROSS, {GROSS: {"day:2026-04-03": 10_000}}),
        "add 300k 3 Apr 2026": (ADD, {ADD: {"day:2026-04-03": 300_000}}),
        "add 300k 3 Apr 2025 law 20000": (ADD, {ADD: {"day:2025-04-03": 300_000}}),
        "non 260k 20 Mar 2016 London law 2500": (NON, {NON: {"day:2016-03-20": 260_000}}),
        "non 260k Mar 2016 London law 2500": (NON, {NON: {"2016-03": 260_000}}),
        "isa 10k Mar 2020 law 2000-2500": (GROSS, {GROSS: {"2020-03": 10_000}}),
        "isa 10k 3 Apr 2021 law 2000": (GROSS, {GROSS: {"day:2021-04-03": 10_000}}),
        "isa 10k Feb 2021 law 2000": (GROSS, {GROSS: {"2021-02": 10_000}}),
    }  # fmt: skip
    home = {
        "value": 200_000,
        FLAG: {2026: True},
        "main_residential_property_purchased_is_first_home": {2012: True},
        "main_residential_property_purchased_with_mortgage": {2012: True},
        "main_residential_property_purchased_is_in_uk": {2012: True},
        "lifetime_isa_first_time_buyer": {2012: True},
        "lifetime_isa_months_since_first_payment": {2012: 24},
    }
    for when in ("2026", "2026-02", "2026-03", "2026-06", "2027-02", "2025"):
        cases[f"isa first home paid {when}, bought 2026 law 0"] = (
            GROSS, {**home, GROSS: {when: 10_000}, HOME: {when: 10_000}},
        )  # fmt: skip
    cases["isa first home paid 2026, bought 2026-03 law 0"] = (
        GROSS, {**home, FLAG: {"2026-03": True}, GROSS: {"2026": 10_000}, HOME: {"2026": 10_000}},
    )  # fmt: skip
    cases["isa first home paid 2026-06, bought 2026-06 law 0"] = (
        GROSS, {**home, FLAG: {"2026-06": True}, GROSS: {"2026-06": 10_000}, HOME: {"2026-06": 10_000}},
    )  # fmt: skip
    years = range(2015, 2030)
    table = {}
    for label, (name, row) in cases.items():
        table[label] = attempt(
            lambda: [x[0] for x in read(Simulation(situation=homes([row])), name, years)]
        )
    show("rates2", table)
