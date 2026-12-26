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
    print("\n".join(lines))
    assert False, "probe"


OUT = ["land_and_buildings_transaction_tax", "expected_lbtt", "household_tax", "household_net_income"]


def second_home(year, price, region="SCOTLAND"):
    return (
        year,
        {"buyer": {"age": 42, "employment_income": 36000}},
        [(["buyer"], {})],
        {"region": region, "tenure_type": "OWNED_OUTRIGHT", "additional_residential_property_purchased": price},
    )


def test_probe():
    cases = []
    for year in (2015, 2016, 2017, 2025):
        for price in (0, 39999, 40000, 200000, 1000000, 3000000):
            cases.append((f"price {price}", *second_home(year, price)))
    cases.append(("england 200000", *second_home(2015, 200000, "NORTH_EAST")))
    table(OUT, cases)
