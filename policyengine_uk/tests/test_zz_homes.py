"""Made-up homes: each design in all four nations."""
import random

NATIONS = ("SCOTLAND", "NORTH_EAST", "WALES", "NORTHERN_IRELAND")
CHECKED = (2015, 2016, 2017)
LATER = (2018, 2021, 2024, 2026)


def designs(y):
    r = random.Random(y)
    pa = {2015: 10_600, 2016: 11_000, 2017: 11_500}.get(y, 12_500)
    lim = {2015: 31_785, 2016: 32_000, 2017: 33_500}.get(y, 37_500)
    def near():  # pay close to the limits
        return pa + r.choice([31_500, lim, r.randrange(31_000, 32_600, 100), r.randrange(5_000, 90_000, 100)])
    out = []
    n = 5 if y in CHECKED else 1
    for k in range(n):
        out += [
            ("pay", {"employment_income": near()}),
            ("trade", {"self_employment_income": near()}),
            ("rent", {"employment_income": near() - 12_000, "property_income": 12_000 + 100 * k}),
            ("interest", {"employment_income": near() - r.randrange(0, 8_000, 100), "savings_interest_income": r.randrange(500, 12_000, 100)}),
            ("dividends", {"employment_income": near(), "dividend_income": r.randrange(1_000, 20_000, 100)}),
            ("gift", {"employment_income": near() + 1_000, "gift_aid": 4 * r.randrange(50, 1_000, 25)}),
            ("contribution", {"employment_income": near(), "savings_interest_income": r.choice([0, 0, 3_000, 9_000]), "personal_pension_contributions": r.randrange(1_000, 12_000, 500)}),
            ("charge", {"employment_income": near(), "savings_interest_income": r.choice([0, 0, 5_000, 15_000]), "personal_pension_contributions": r.choice([0, 10_000, 20_000]), "employer_pension_contributions": r.randrange(41_000, 60_000, 1_000)}),
            ("taper", {"employment_income": 100_000 + 500 * r.randrange(0, 120), "property_income": r.choice([0, 6_000])}),
            ("married", {"employment_income": near()}),
            ("family", {"employment_income": near() - r.randrange(0, 3_000, 100)}),
            ("carer", {"self_employment_income": near()}),
        ]
    return out


def homes():
    return [(kind, inputs, y, n) for y in CHECKED + LATER for kind, inputs in designs(y) for n in NATIONS]


def situation(chosen):
    s = {"people": {}, "benunits": {}, "households": {}}
    for i, (kind, inputs, y, n) in enumerate(chosen):
        at = lambda d: {k: {y: v} for k, v in d.items()}
        first = {"age": 40, **inputs}
        if "employer_pension_contributions" in inputs and y == 2015:
            first["pension_input_share_before_9_july_2015"] = 0
        people = {"a": first}
        unit = {"would_claim_uc": True}
        home = {"region": n, "tenure_type": "OWNED_OUTRIGHT"}
        if kind in ("married", "family"):
            people["b"] = {"age": 38, "employment_income": 4_000 if kind == "married" else 0, "would_claim_marriage_allowance": True}
            first["would_claim_marriage_allowance"] = True
            unit["is_married"] = True
        if kind == "family":
            for c in range(5):
                people[f"c{c}"] = {"age": 3 + 2 * c}
            home |= {"tenure_type": "RENT_FROM_COUNCIL", "rent": 26_000}
        names = [f"{m}{i}" for m in people]
        s["people"] |= {k: at(v) for k, v in zip(names, people.values())}
        s["benunits"][f"b{i}"] = {"members": names, **at(unit)}
        s["households"][f"h{i}"] = {"members": names, **at(home)}
    return s


def test_homes():
    import pytest
    from policyengine_uk import Simulation

    every = homes()
    cells = {}
    for y in CHECKED + LATER:
        chosen = [(i, h) for i, h in enumerate(every) if h[2] == y]
        sim = Simulation(situation=situation([h for _, h in chosen]))
        columns = [sim.calculate(v, y, map_to="household") for v in ("income_tax", "universal_credit", "carers_allowance_earnings", "household_net_income")]
        for j, (i, _) in enumerate(chosen):
            cells[i] = "/".join(f"{float(c[j]):.2f}".replace(".00", "") for c in columns)
    lines, line = [], ""
    for i in sorted(cells):
        cell = f"{i}:{cells[i]} "
        if len(line) + len(cell) > 390:
            lines.append("H " + line)
            line = ""
        line += cell
    pytest.fail("\n".join(["homes"] * 3 + [*lines, "H " + line]), pytrace=False)
