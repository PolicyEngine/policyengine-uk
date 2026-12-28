"""Made-up homes for one comparison. Run as a script it prints the model's figures."""
import json, random, sys

YEARS = {"ENGLAND": range(2022, 2028), "WALES": range(2022, 2028),
         "SCOTLAND": range(2022, 2028), "NORTHERN_IRELAND": range(2022, 2028)}
REGION = {"ENGLAND": "NORTH_WEST", "WALES": "WALES", "SCOTLAND": "SCOTLAND", "NORTHERN_IRELAND": "NORTHERN_IRELAND"}
PER = {"ENGLAND": 70, "WALES": 45, "SCOTLAND": 70, "NORTHERN_IRELAND": 10}


def pence(r, low, high):
    return round(r.uniform(low, high), 2)


def person(r, year, nation, old, kind):
    p = {"age": r.choice([68, 69, 72, 76, 81]) if old else r.choice([55, 58, 61])}
    if old:
        p["state_pension_reported"] = pence(r, 6_000, 12_900)
        p["private_pension_income"] = pence(r, 0, r.choice([3_000, 9_000, 25_000, 60_000]))
    else:
        p["private_pension_income"] = pence(r, 8_000, 20_000)
    if old and kind["child"]:
        p["private_pension_income"] = pence(r, 25_000, 75_000)
    if old and kind["share"] and p["private_pension_income"] > 700:
        p["part_2_capital_income"] = p["part_2_capital_income_in_private_pension"] = pence(r, 100, 700)
        p["part_2_capital_value"] = r.choice([9_999, 10_000, 10_001, 14_000])
    if kind["pay"] and r.random() < 0.7:
        p["employment_income_before_lsr"] = pence(r, 200, r.choice([3_000, 8_000, 20_000]))
    if kind["trade"] and r.random() < 0.7:
        p["self_employment_income"] = pence(r, 200, 12_000)
    if kind["capital"]:
        if r.random() < 0.6:
            p["savings_interest_income"] = pence(r, 50, r.choice([800, 6_000, 60_000]))
        if r.random() < 0.4:
            p["dividend_income"] = pence(r, 50, r.choice([800, 6_000, 40_000]))
        if r.random() < 0.4:
            p["property_income"] = pence(r, 1_100, r.choice([4_000, 9_000]))
            if r.random() < 0.3:
                p["property_finance_costs"] = pence(r, 100, 3_000)
    if nation == "SCOTLAND" and kind["supplement"]:
        p["carers_allowance_supplement"] = pence(r, 300, 600)
    return p


def homes(year):
    r = random.Random(3013_000 + year)
    out = []
    for nation in YEARS:
        for i in range(PER[nation]):
            kind = {"pay": r.random() < 0.45, "trade": r.random() < 0.2,
                    "capital": r.random() < 0.85, "supplement": r.random() < 0.15, "child": r.random() < 0.08, "share": r.random() < 0.08}
            if kind["child"]:
                kind["trade"] = False
            couple = r.random() < 0.65
            people = [person(r, year, nation, True, kind)]
            if couple:
                people.append(person(r, year, nation, r.random() < 0.8, {**kind, "share": False}))
            # A year near the full new State Pension, where the Pension Tax Allowance is.
            if year == 2027 and not kind["child"] and not kind["share"] and r.random() < 0.5:
                people[0]["state_pension_reported"] = pence(r, 12_600, 13_036)
                people[0]["private_pension_income"] = 0
            out.append({"nation": nation, "people": people, "married": couple and r.random() < 0.9,
                        "council_tax": pence(r, 1_200, 3_600), "kind": kind})
    return out


BEN = ["child_benefit", "council_tax_reduction_tax_deduction", "council_tax_reduction_applicable_income",
       "council_tax_reduction_applicable_amount", "simulated_council_tax_reduction_benunit",
       "council_tax_reduction_pensioner"]
PER_PERSON = ["income_tax_before_winter_fuel_payment_charge", "personal_allowance", "marriage_allowance_tax_reduction",
              "pension_tax_allowance", "ni_class_1_employee", "pension_credit_self_employment_deductions",
              "council_tax_reduction_scotland_self_employment_deductions", "income_tax_charges", "state_pension",
              "council_tax_reduction_income_tax_on_other_counted_income"]


def situation(some, year):
    people, benunits, households = {}, {}, {}
    for i, h in enumerate(some):
        names = []
        for j, p in enumerate(h["people"]):
            people[f"p{i}_{j}"] = {k: {year: v} for k, v in {**p, "is_claimant_or_partner": True}.items()}
            names.append(f"p{i}_{j}")
        if h["kind"]["child"]:
            people[f"p{i}_c"] = {"age": {year: 8}}
            names.append(f"p{i}_c")
        benunits[f"b{i}"] = {"members": names, "is_married": {year: h["married"]}}
        households[f"h{i}"] = {"members": names, "region": {year: REGION[h["nation"]]}, "council_tax": {year: h["council_tax"]}}
    return {"people": people, "benunits": benunits, "households": households}


def figures(year):
    import policyengine_uk
    from policyengine_uk import Simulation
    some = homes(year)
    sim = Simulation(situation=situation(some, year))
    b = {n: [float(x) for x in sim.calculate(n, year)] for n in BEN}
    p = {n: [float(x) for x in sim.calculate(n, year)] for n in PER_PERSON}
    out, k = [], 0
    for i, h in enumerate(some):
        n = len(h["people"]) + h["kind"]["child"]
        out.append({**{x: b[x][i] for x in BEN}, **{x: p[x][k:k + n] for x in PER_PERSON}})
        k += n
    s = sim.tax_benefit_system.parameters.gov.hmrc.income_tax.rates.scotland.rates.brackets
    return {"file": policyengine_uk.__file__, "homes": out, "scotland": [[float(x.threshold(f"{year}-05-01") or 0), float(x.rate(f"{year}-05-01") or 0)] for x in s if x.rate(f"{year}-05-01") is not None]}


if __name__ == "__main__":
    json.dump({str(y): figures(y) for y in map(int, sys.argv[2:])}, open(sys.argv[1], "w"))
