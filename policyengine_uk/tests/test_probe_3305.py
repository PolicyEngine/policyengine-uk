import pytest

from policyengine_uk import Simulation


def run(year, people, units, home, outputs):
    """people: name -> inputs; units: list of (names, inputs); home: inputs."""
    dated = lambda d: {k: {year: v} for k, v in d.items()}
    situation = {
        "people": {n: dated(d) for n, d in people.items()},
        "benunits": {
            f"b{i}": {"members": m, **dated(d)} for i, (m, d) in enumerate(units)
        },
        "households": {"h": {"members": list(people), **dated(home)}},
    }
    sim = Simulation(situation=situation)
    row = []
    for name in outputs:
        try:
            row.append(f"{float(sim.calculate(name, year).sum()):.2f}")
        except Exception as error:
            row.append(type(error).__name__)
    return row


def table(outputs, cases):
    lines = ["| case | year | " + " | ".join(outputs)]
    for name, year, *rest in cases:
        try:
            row = run(year, *rest, outputs)
        except Exception as error:
            row = [f"{type(error).__name__}: {str(error)[:120]}"]
        lines.append(f"| {name} | {year} | " + " | ".join(row))
    pytest.fail("\n".join(lines), pytrace=False)


OUT = [
    "simulated_council_tax",
    "council_tax_discount_rate",
    "simulated_council_tax_less_discounts",
    "council_tax",
    "household_net_income",
]
CATEGORY = "council_tax_liability_disregard_category"
RELEVANT = "is_relevant_person_for_council_tax_exemption"
IMPAIRED = {CATEGORY: "SEVERELY_MENTALLY_IMPAIRED"}


def home(year, region, people, band="D", relevant=(), extra=None, amount=1800):
    from policyengine_uk.system import system

    named = {f"p{i}": dict(p) for i, p in enumerate(people)}
    if RELEVANT in system.variables:
        for i in relevant:
            named[f"p{i}"][RELEVANT] = True
    units = [([n], {}) for n in named if named[n]["age"] >= 18]
    minors = [n for n in named if named[n]["age"] < 18]
    if units:
        units[0][0].extend(minors)
    else:
        units = [(minors, {})]
    inputs = {"region": region, "council_tax_band": band, "council_tax_band_d_amount": amount, **(extra or {})}
    return (year, named, units, inputs)


def test_probe():
    tenants = [{"age": a, **IMPAIRED, "council_tax_reduction_liable_person": False} for a in (41, 48, 55)]
    let = {"tenure_type": "RENT_PRIVATELY", "rent": 21600}
    impaired = {"age": 49, **IMPAIRED}
    cases = []
    for year in (2023, 2024, 2025, 2026):
        cases.append(("HMO, three impaired tenants", *home(year, "SOUTH_EAST", tenants, extra=let)))
    cases += [
        ("HMO band H", *home(2026, "SOUTH_EAST", tenants, "H", extra=let)),
        ("HMO band H at 2700", *home(2026, "SOUTH_EAST", tenants, "H", extra=let, amount=2700)),
        ("HMO wales", *home(2026, "WALES", tenants, extra=let)),
        ("impaired adult alone", *home(2026, "SOUTH_EAST", [impaired])),
        ("impaired by definition only, england", *home(2026, "SOUTH_EAST", [{"age": 58}])),
        ("impaired by definition only, wales", *home(2026, "WALES", [{"age": 58}])),
        ("impaired by definition only, wales I", *home(2026, "WALES", [{"age": 58}], "I")),
        ("two impaired by definition, wales I", *home(2026, "WALES", [{"age": 58}, {"age": 60}], "I")),
    ]
    for year in (2019, 2025, 2026):
        cases.append(("wales care leaver, impaired, baby", *home(year, "WALES", [{"age": 22}, impaired, {"age": 0}], relevant=[0])))
    cases += [
        ("same, no baby", *home(2026, "WALES", [{"age": 22}, impaired], relevant=[0])),
        ("same with baby, band I", *home(2026, "WALES", [{"age": 22}, impaired, {"age": 0}], "I", relevant=[0])),
        ("wales care leaver and baby", *home(2026, "WALES", [{"age": 22}, {"age": 0}], relevant=[0])),
        ("wales student, impaired, baby", *home(2026, "WALES", [{"age": 22}, impaired, {"age": 0}], relevant=[0])),
        ("scot care leaver, impaired, baby", *home(2026, "SCOTLAND", [{"age": 22}, impaired, {"age": 0}], relevant=[0])),
        ("england student alone", *home(2026, "SOUTH_EAST", [{"age": 22}], relevant=[0])),
        ("england student + adult", *home(2026, "SOUTH_EAST", [{"age": 39}, {"age": 22}], relevant=[1])),
        ("england 17 alone", *home(2026, "SOUTH_EAST", [{"age": 17}])),
        ("england 17 alone", *home(1994, "SOUTH_EAST", [{"age": 17}])),
        ("england 17 alone", *home("year:1994-04:1", "SOUTH_EAST", [{"age": 17}])),
        ("england 17 alone", *home("year:1995-04:1", "SOUTH_EAST", [{"age": 17}])),
        ("england ordinary adult", *home(2026, "SOUTH_EAST", [{"age": 39}])),
        ("student, council tax entered", *home(2026, "SOUTH_EAST", [{"age": 22}], relevant=[0], extra={"council_tax": 1800})),
    ]
    table(OUT, cases)
