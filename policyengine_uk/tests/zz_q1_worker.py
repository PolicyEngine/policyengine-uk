"""Throwaway worker for a review: draws homes and saves results. Not for merging."""
import json
import random
import sys

import numpy as np

COUNCILS = [("LONDON", "MERTON"), ("LONDON", "NEWHAM"), ("LONDON", "KINGSTON_UPON_THAMES"), ("NORTH_WEST", "MANCHESTER"),
            ("SCOTLAND", "GLASGOW_CITY"), ("WALES", "CARDIFF"), ("NORTHERN_IRELAND", "BELFAST")]
READ = ["housing_benefit_applicable_income", "housing_benefit_applicable_income_disregard", "housing_benefit_net_earnings",
        "housing_benefit_pre_benefit_cap", "housing_benefit", "council_tax_reduction_applicable_income",
        "council_tax_reduction_working_age_applicable_income", "council_tax_reduction_net_earnings", "council_tax_reduction_tax_deduction",
        "council_tax_benefit", "council_tax_reduction_devolved_working_age", "pension_credit", "income_support", "universal_credit", "tax_credits", "child_benefit",
        "in_receipt_of_savings_credit_only", "council_tax_reduction_working_age_earnings_disregard", "esa_income", "jsa_income", "benefit_cap_reduction", "housing_benefit_childcare_earnings_limit", "housing_benefit_on_passporting_benefit"]
PERSON = ["income_tax_before_winter_fuel_payment_charge", "national_insurance", "basic_income", "is_claimant_or_partner"]


def draw(year, count, seed, flat=False):
    r = random.Random(seed)
    y = str(year)
    people, units, homes, notes = {}, {}, {}, []
    for h in range(count):
        region, council = r.choice(COUNCILS)
        fams = []
        for f in range(r.choice([1, 1, 2])):
            old = r.random() < 0.5
            adults = r.choice([1, 1, 2])
            kids = 0 if old else r.choice([0, 0, 1, 2])
            fam = []
            for a in range(adults):
                p = {"age": r.randint(67, 84) if old else r.randint(26, 60), "state_pension": r.choice([0, 9000]) if old else 0}
                p["employment_income"] = r.choice([0, 0, 260, 520, 5200, 12570, 17570, 30000])
                p["self_employment_income"] = r.choice([0, 0, 0, -5000, 8000])
                p["private_pension_income"] = r.choice([0, 0, 5000, 13570])
                p["property_income"] = r.choice([0, 0, 0, 3000, 40000])
                p["savings_interest_income"] = r.choice([0, 0, 0, 400])
                p["statutory_sick_pay"] = r.choice([0, 0, 0, 0, 1000])
                p["weekly_hours"] = 20 if p["employment_income"] > 5000 else 5
                if r.random() < 0.15 and p["employment_income"] > 0:
                    p["employment_income_tax_paid"] = r.choice([0, 100, 800])
                fam.append(p)
            for k in range(kids):
                fam.append({"age": r.randint(1, 15)})
            fam[0]["spousal_maintenance_income"] = r.choice([0, 0, 0, 10000])
            claim = dict(would_claim_uc=r.random() < 0.15, would_claim_pc=r.random() < 0.3)
            pay = [r.choice([1000, 2000, 5200, 14000, 20000, -2000]) if i < adults else r.choice([0, 1000]) for i in range(len(fam))]
            fams.append((fam, claim, pay))
        rent = r.choice([5200, 9000, 13000])
        for twin in (0, 1):
            members = []
            for f, (fam, claim, pay) in enumerate(fams):
                names = []
                for i, p in enumerate(fam):
                    n = f"h{h}w{twin}f{f}p{i}"
                    people[n] = {k: {y: v} for k, v in p.items()}
                    if not flat:
                        people[n]["basic_income"] = {y: pay[i] * twin}
                    names.append(n)
                units[f"h{h}w{twin}f{f}"] = {"members": names, **{k: {y: v} for k, v in claim.items()},
                    "housing_benefit_eligible": {y: True}, "would_claim_housing_benefit": {y: True}, "housing_benefit_eligible_rent": {y: rent}}
                members += names
                if twin:
                    notes.append(f"{council} f{f} " + " ".join("/".join(f"{k[:6]}{v}" for k, v in p.items() if v) for p in fam) + f" bi{pay} " + "".join(k[-2:] for k, v in claim.items() if v))
            homes[f"h{h}w{twin}"] = {"members": members, "region": {y: region}, "local_authority": {y: council},
                "council_tax_reduction_maximum_eligible_liability": {y: 3000}, "council_tax": {y: 3000}}
    return dict(people=people, benunits=units, households=homes), notes


SW = "gov.contrib.ubi_center.basic_income.interactions."


def main(out):
    from policyengine_uk import Simulation

    data, notes = {}, {}
    for year in (2017, 2022, 2025, 2030):
        for counted in (0, 1):
            for taxed in (0, 1):
                key = f"{year}|{counted}|{taxed}"
                s, n = draw(year, 45, year * 100 + counted * 2 + taxed)
                span = "2015-01-01.2031-12-31"
                sim = Simulation(situation=s, reform={SW + "include_in_means_tests": {span: bool(counted)}, SW + "include_in_taxable_income": {span: bool(taxed)}})
                unit = np.array(sim.populations["benunit"].members_entity_id)
                claim = np.array(sim.calculate("is_claimant_or_partner", year))
                for v in READ:
                    if v in sim.tax_benefit_system.variables:
                        data[f"{key}|{v}"] = np.array(sim.calculate(v, year), dtype=float)
                size = sim.populations["benunit"].count
                for v in PERSON[:3]:
                    x = np.array(sim.calculate(v, year), dtype=float)
                    data[f"{key}|{v}"] = np.bincount(unit, x * claim, size)
                    data[f"{key}|all_{v}"] = np.bincount(unit, x, size)
                notes[key] = [list(s["benunits"]), n]
    np.savez(out, **data)
    json.dump(notes, open(out + ".json", "w"))


if __name__ == "__main__":
    main(sys.argv[1])
