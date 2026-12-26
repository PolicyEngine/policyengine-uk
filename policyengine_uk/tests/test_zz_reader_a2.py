"""Throwaway reading aid: prints tables, compares nothing. Not for merging."""

import base64
import json
import random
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


def show(tag, data):
    blob = base64.b85encode(
        zlib.compress(json.dumps(data, separators=(",", ":")).encode(), 9)
    ).decode()
    n = 370
    lines = [blob[i : i + n] for i in range(0, len(blob), n)]
    text = "\n".join(f"ZZ {tag} {i} {len(lines)} {x}" for i, x in enumerate(lines))
    pytest.fail("\n" + text, pytrace=False)


def attempt(f):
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


FORMS = [
    "2026", "2026-01", "2026-02", "2026-03", "2026-04", "2026-06", "2026-12",
    "2027-01", "2027-02", "2027-03", "2026-01-01", "day:2026-01-01",
    "day:2026-01-02", "day:2026-03-31", "day:2026-04-01", "day:2026-04-05",
    "day:2026-04-06", "day:2026-06-15", "2026-06-15", "day:2026-06-15:30",
    "year:2026-01-01", "year:2026-01-15", "year:2026-04", "year:2026-04-06",
    "month:2026-01:12", "month:2026-04:12", "month:2026-06:3", "month:2026-01:24",
    "month:2026-04:24", "year:2026-04:2", "year:2026:2", "year:2026-01:2",
    "2026-W23", "week:2026-W23", "ETERNITY", "eternity", "2026-13", "nonsense",
    "month:2026-06-15",
]  # fmt: skip


@pytest.mark.parametrize("route", ["build", "edit", "axis"])
def test_forms(route):
    years = range(2024, 2030)
    table = {}
    for name, value in VALUES.items():
        for form in FORMS:

            def run():
                row = {GROSS: {2012: 10_000}} if name == HOME else {}
                if route == "build":
                    sim = Simulation(situation=homes([{**row, name: {form: value}}]))
                elif route == "edit":
                    sim = Simulation(situation=homes([row]))
                    sim.calculate(SDLT, 2026)
                    sim.set_input(name, form, [value])
                else:
                    axis = dict(name=name, period=form, count=2, min=0, max=value)
                    sim = Simulation(situation=homes([row], axes=[[axis]]))
                return read(sim, name, years)

            table[f"{name}|{form}"] = attempt(run)
    show(f"forms-{route}", table)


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
    years = range(2014, 2030)
    table = {}
    for label, (name, row) in cases.items():
        table[label] = attempt(
            lambda: [x[0] for x in read(Simulation(situation=homes([row])), name, years)]
        )
    show("rates", table)


PAIR = [
    None, "2025", "2026", "2027", "year:2025:3", "year:2026:3", "2026-01",
    "2026-06", "2027-02", "year:2026-04", "year:2026-04:2", "day:2026-05-05",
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

            table[f"edit {a}|{b}"] = attempt(edit)
    show("own", table)


def test_drawn_mixed_homes():
    """Two or three homes, each with entries of its own kind, year and length."""
    rng = random.Random(3512)
    years = range(2023, 2031)
    table = {}
    for n in range(90):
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


def frame(year, prices=1.0):
    n = 6
    return UKSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": range(1, n + 1),
                "person_benunit_id": range(1, n + 1),
                "person_household_id": range(1, n + 1),
                "age": [30, 40, 50, 62, 35, 45],
                "employment_income": [20_000.0, 0, 35_000, 0, 60_000, 12_000],
                GROSS: [10_000.0, 0, 4_000, 5_000, 0, 1],
                HOME: [10_000.0, 0, 0, 0, 0, 0],
            }
        ),
        benunit=pd.DataFrame({"benunit_id": range(1, n + 1)}),
        household=pd.DataFrame(
            {
                "household_id": range(1, n + 1),
                "household_weight": [1.0, 2, 3, 4, 5, 6],
                "region": ["LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "NORTH_EAST", "LONDON"],
                "tenure_type": ["OWNED_OUTRIGHT"] * n,
                "rent": [0.0] * n,
                "council_tax": [0.0] * n,
                "main_residence_value": [300_000.0 * prices] * n,
                FLAG: [True, True, True, False, False, True],
                ADD: [300_000.0 * prices, 0, 250_000, 1e6, 0, 40_000],
                NON: [0.0, 400_000 * prices, 0, 0, 260_000, 150_000],
            }
        ),
        fiscal_year=year,
    )


def test_datasets():
    years = list(range(2024, 2036))
    table = {}

    def totals(sim, weigh=False):
        out = {}
        for v in TAXES + [ISA, FLAG, ADD, NON, GROSS, HOME, "gov_tax"]:
            row = []
            for y in years:
                x = sim.calculate(v, y)
                row.append(round(float(x.sum()), 2))
            out[v] = row
        return out

    single = lambda: frame(2026)
    multi = lambda: UKMultiYearDataset(datasets=[frame(2026)])
    three = lambda: UKMultiYearDataset(datasets=[frame(y, 1 + (y - 2025) / 10) for y in (2025, 2026, 2027)])
    reform = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": 13_000}
    for label, data in (("single", single), ("multi", multi), ("three", three)):
        for cls in (Simulation, Microsimulation):
            key = f"{label} {cls.__name__}"
            table[key] = attempt(lambda: totals(cls(dataset=data())))
            table[key + " reform"] = attempt(lambda: totals(cls(dataset=data(), reform=reform)))
            table[key + " baseline"] = attempt(lambda: totals(cls(dataset=data(), reform=reform).baseline))
            table[key + " clone"] = attempt(lambda: totals(cls(dataset=data()).clone()))
            table[key + " branch"] = attempt(lambda: totals(cls(dataset=data()).get_branch("b")))
    table["subsample"] = attempt(lambda: totals(Microsimulation(dataset=multi()).subsample(4, seed="a")))

    def edited(form):
        sim = Microsimulation(dataset=multi())
        sim.calculate(SDLT, 2028)
        sim.set_input(ADD, form, np.array([500_000.0] * 6))
        return totals(sim)

    for form in ("2028", "2028-06", "year:2028-04"):
        table[f"edit {form}"] = attempt(lambda: edited(form))
    table["frame"] = attempt(
        lambda: totals(Microsimulation(dataset=Microsimulation(dataset=multi()).to_input_dataframe()))
    )
    situation = homes([{ADD: {2026: 300_000}, GROSS: {2026: 10_000}}, {FLAG: {2026: True}}])
    table["situation's own dataset"] = attempt(
        lambda: totals(Simulation(dataset=Simulation(situation=situation).dataset))
    )
    table["micro situation"] = attempt(lambda: totals(Microsimulation(situation=situation)))

    def rebuilt():
        sim = Simulation(situation=situation)
        sim.build_from_multi_year_dataset(multi())
        return totals(sim)

    table["situation then data"] = attempt(rebuilt)

    def donor(multi, situation):
        sim = Simulation(situation=situation)
        sim.build_from_populations(Simulation(dataset=multi()).populations)
        return totals(sim)

    table["donor data"] = attempt(lambda: donor(multi, situation))
    show("data", table)
