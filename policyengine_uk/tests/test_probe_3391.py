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
    "housing_benefit_meals_deduction",
    "housing_benefit",
    "jsa_contrib",
    "carers_allowance",
    "carer_support_payment",
    "scottish_carer_supplement",
    "household_net_income",
]


def meals(year, children, kind="AT_LEAST_THREE_A_DAY", rent=15600, tenure="RENT_FROM_COUNCIL"):
    people = {"claimant": {"age": 70}}
    for i, child in enumerate(children):
        people[f"child{i}"] = child
    unit = {"would_claim_housing_benefit": True, "meals_included_in_rent": kind, "benunit_rent": rent}
    unit.pop("benunit_rent")
    home = {"region": "LONDON", "tenure_type": tenure, "rent": rent}
    return (year, people, [(list(people), unit)], home)


def carer(year, weeks, region="LONDON", age=41):
    person = {
        "age": age,
        "care_hours": 40,
        "would_claim_carers_allowance": True,
        "cares_for_severely_disabled_person": True,
        "jsa_contrib_use_assessed_award": True,
        "jsa_contrib_assessed_conditions_met": True,
        "would_claim_jsa_contrib": True,
        "jsa_contrib_assessed_payable_weeks": weeks,
        "jsa_contrib_assessed_weekly_net_earnings": 0,
    }
    return (year, {"carer": person}, [(["carer"], {"would_claim_uc": False})], {"region": region, "tenure_type": "OWNED_OUTRIGHT"})


def test_probe():
    october = {"age": 16, "months_since_last_birthday": 0, "current_education": "UPPER_SECONDARY"}
    november = {"age": 16, "months_since_last_birthday": 11, "current_education": "UPPER_SECONDARY"}
    fifteen = {"age": 15, "current_education": "LOWER_SECONDARY"}
    cases = []
    for year in (2025, 2026, 2027, 2028, 2030):
        cases += [
            ("child 16 on 6 Oct", *meals(year, [october])),
            ("child 16 last Nov", *meals(year, [november])),
            ("child 15", *meals(year, [fifteen])),
        ]
    cases += [
        ("twins 16 on 6 Oct", *meals(2027, [october, october])),
        ("twins 16 on 6 Oct", *meals(2026, [october, october])),
        ("two meals, 16", *meals(2027, [october], "FEWER_THAN_THREE_A_DAY")),
        ("private, breakfast", *meals(2027, [], "BREAKFAST_ONLY", tenure="RENT_PRIVATELY")),
        ("council, breakfast", *meals(2027, [], "BREAKFAST_ONLY")),
        ("council, no meals", *meals(2027, [], "NONE")),
        ("adult only, 3 meals", *meals(2027, [])),
    ]
    for year in (2025, 2026, 2027, 2028, 2030):
        cases += [
            ("carer, 26 weeks JSA", *carer(year, 26)),
            ("carer, no JSA", *carer(year, 0)),
            ("scot carer, 26 weeks", *carer(year, 26, "SCOTLAND")),
        ]
    cases += [("carer 13 weeks", *carer(2027, 13)), ("carer aged 24", *carer(2027, 26, age=24)), ("scot no JSA", *carer(2027, 0, "SCOTLAND"))]
    table(OUT, cases)
