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
    "carers_allowance",
    "carer_support_payment",
    "scottish_carer_supplement",
    "council_tax_reduction_applicable_income",
    "council_tax_benefit",
    "household_benefits",
    "household_net_income",
]


def scot(year, carer, partner=None, tax=2100, region="SCOTLAND", unit=None):
    people = {"carer": {"age": 71, "care_hours": 35, **carer}}
    if partner is not None:
        people["partner"] = {"age": 71, **partner}
    home = {"region": region, "council_tax": tax, "savings": 0}
    return (year, people, [(list(people), {"is_married": False, **(unit or {})})], home)


CSP = "carer_support_payment"
SP = "state_pension"
PP = "private_pension_income"
WWP = "war_widows_pension"
DIFF = {"partners_care_for_same_severely_disabled_person": False}


def test_probe():
    rich = {PP: 19500}
    low = {SP: 3286.40}
    table(
        OUT,
        [
            ("dundee, csp entered", *scot(2024, {**low, CSP: 972.40}, rich)),
            ("dundee, not entered", *scot(2024, low, rich)),
            ("dundee, csp, ca 0", *scot(2024, {**low, CSP: 972.40, "carers_allowance": 0}, rich)),
            ("no pension, csp entered", *scot(2024, {CSP: 4258.80}, rich)),
            ("no pension, not entered", *scot(2024, {}, rich)),
            ("no pension, csp, ca 0", *scot(2024, {CSP: 4258.80, "carers_allowance": 0}, rich)),
            ("moved half way, csp half", *scot(2024, {CSP: 2129.40}, rich)),
            ("moved half way, both halves", *scot(2024, {CSP: 2129.40, "carers_allowance": 2129.40}, rich)),
            ("two carers, csp both", *scot(2024, {CSP: 4258.80, PP: 12000}, {CSP: 4258.80, "care_hours": 35, PP: 12000}, 3500)),
            ("two carers, none entered", *scot(2024, {PP: 12000}, {"care_hours": 35, PP: 12000}, 3500)),
            ("two carers, two people, csp both", *scot(2024, {CSP: 4258.80, PP: 12000, **DIFF}, {CSP: 4258.80, "care_hours": 35, PP: 12000, **DIFF}, 3500)),
            ("same, ca 0", *scot(2024, {CSP: 4258.80, "carers_allowance": 0, PP: 12000, **DIFF}, {CSP: 4258.80, "carers_allowance": 0, "care_hours": 35, PP: 12000, **DIFF}, 3500)),
            ("same, none entered", *scot(2024, {PP: 12000, **DIFF}, {"care_hours": 35, PP: 12000, **DIFF}, 3500)),
            ("pilot 2023, 19 weeks csp", *scot(2023, {CSP: 1458.25}, rich)),
            ("pilot 2023, not entered", *scot(2023, {}, rich)),
            ("csp entered 2025", *scot(2025, {**low, CSP: 1045.20}, rich)),
            ("not entered 2025", *scot(2025, low, rich)),
            ("single sp 5200", *scot(2025, {SP: 5200, PP: 16000})),
            ("single sp 5200", *scot(2026, {SP: 5200, PP: 16000})),
            ("war widow, small sp", *scot(2026, {SP: 3584.88, PP: 16000, WWP: 10400})),
            ("war widow, small sp, csp 0", *scot(2026, {SP: 3584.88, PP: 16000, WWP: 10400, CSP: 0})),
            ("war widow, no sp", *scot(2026, {PP: 19000, WWP: 10400})),
            ("war widow, no sp, csp 0", *scot(2026, {PP: 19000, WWP: 10400, CSP: 0})),
            ("war widow, no sp", *scot(2025, {PP: 19000, WWP: 10400})),
            ("war widow, sp 9000", *scot(2026, {SP: 9000, PP: 10000, WWP: 10400})),
            ("war widow england no sp", *scot(2026, {PP: 19000, WWP: 10400}, region="NORTH_EAST")),
            ("war widow aged 45, scotland", *scot(2026, {"age": 45, WWP: 10400})),
            ("same, no wwp", *scot(2026, {"age": 45})),
            ("guarantee credit, csp 0", *scot(2026, {"age": 70, SP: 7200, CSP: 0})),
            ("aged 60, esa 5200", *scot(2026, {"age": 60, "esa_contrib_reported": 5200, PP: 4500})),
        ],
    )
