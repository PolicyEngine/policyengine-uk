import json
import random
import sys


def homes(count=900):
    rng = random.Random(3123)
    out = []
    for n in range(count):
        year = rng.choice([2010, 2013, 2016, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2026, 2026, 2029, 2035])
        council, country = rng.choice([("MERTON", "ENGLAND"), ("OXFORD", "ENGLAND"), ("NEWHAM", "ENGLAND"), ("WESTMINSTER", "ENGLAND"), ("KINGSTON_UPON_THAMES", "ENGLAND"), ("LEEDS", "ENGLAND"), ("GLASGOW_CITY", "SCOTLAND"), ("CARDIFF", "WALES"), ("BELFAST", "NORTHERN_IRELAND")])
        group = rng.randrange(6)  # which sets of facts are entered
        people, units = {}, {}
        k = rng.choice([1, 2, 2, 3, 4])
        for f in range(k):
            members = []
            for j in range(rng.choice([1, 1, 2, 3])):
                name = f"w{n}_{f}_{j}"
                x = dict(age=rng.choice([0, 16, 17, 18, 18, 19, 25, 45, 67, 70, 80]) if (f or j) else rng.choice([30, 67, 72, 80]),
                         employment_income=rng.choice([0, 0, 0, 9000, 25220, 31459.48, 60000]),
                         self_employment_income=rng.choice([0, 0, 0, -5000, 4000]),
                         state_pension=rng.choice([0, 0, 0, 9000]),
                         weekly_hours=rng.choice([0, 15.99, 16, 40]),
                         in_HE=rng.random() < 0.15, in_FE=rng.random() < 0.1,
                         is_in_approved_training=rng.random() < 0.15,
                         is_blind=rng.random() < 0.08, dla_sc=rng.choice([0, 0, 0, 0, 3000]),
                         pays_rent_to_householder=bool(f or j) and rng.random() < 0.3,
                         householder_rent_agreement_type=rng.choice(["UNKNOWN", "UNKNOWN", "COMMERCIAL", "NON_COMMERCIAL"]),
                         householder_relationship=rng.choice(["UNKNOWN", "UNKNOWN", "CLOSE_RELATIVE", "PARENT", "NOT_CLOSE_RELATIVE"]),
                         rent_paid_as_lodger=rng.choice([0, 0, 2600]),
                         council_tax_liability_disregard_category=rng.choice(["UNKNOWN", "NOT_DISREGARDED", "NOT_DISREGARDED", "SEVERELY_MENTALLY_IMPAIRED", "STUDENTS_ETC"]),
                         is_household_head=f == 0 and j == 0)
                if group == 1:
                    x["council_tax_reduction_liable_person"] = rng.random() < 0.5
                if group == 2:
                    x["council_tax_resident_interest"] = rng.choice(["FREEHOLDER", "NON_INFERIOR_LEASEHOLDER", "RESIDENT_ONLY", "RESIDENT_ONLY", "UNKNOWN"])
                if group == 3:
                    x["is_liable_for_household_rent"] = rng.random() < 0.5
                if group == 4:
                    x["is_claimant_or_partner"] = j == 0
                if rng.random() < 0.1:
                    x["pension_credit_non_dependant_exception"] = rng.choice(["CO_OWNER", "LODGER_HOUSEHOLD", "HOME_ELSEWHERE", "CHARITY_CARER"])
                people[name] = x
                members.append(name)
            u = dict(members=members, liable_for_share_of_household_rent=rng.random() < 0.5,
                     non_dependant_normally_resides_with=rng.choice(["EVERY_JOINT_OCCUPIER"] * 2 + ["HOUSEHOLD_HEAD_FAMILY", "OTHER_JOINT_OCCUPIERS"]),
                     would_claim_uc=rng.random() < 0.4, would_claim_pc=rng.random() < 0.5,
                     would_claim_council_tax_reduction=rng.random() < 0.95)
            if group == 5 and k > 0:
                u["council_tax_reduction_joint_liability_share"] = rng.choice([0, 0.5, 0.3333, 1])
            if rng.random() < 0.5:
                u["pension_credit_eligible_housing_costs"] = rng.choice([520, 5200, 12000])
                u["would_claim_pc"] = True
            units[f"w{n}_{f}"] = u
        out.append(dict(year=year, group=group, people=people, units=units, home=dict(country=country, local_authority=council, council_tax=rng.choice([0, 100, 1800, 3000]), rent=rng.choice([0, 9000]), savings=rng.choice([0, 0, 7000, 20000]), tenure_type="RENT_PRIVATELY")))
    return out


PICK = [12, 40, 726, 749, 815, 105, 163, 190, 310, 443, 463, 522, 529, 547, 705, 76, 762, 83, 831, 847, 478, 167]


def run():
    import numpy as np
    from policyengine_uk import CountryTaxBenefitSystem, Simulation

    known = CountryTaxBenefitSystem().variables
    every, out = homes(), {}
    P = ["is_claimant_or_partner", "council_tax_reduction_liable_person", "is_liable_for_household_rent", "council_tax_reduction_individual_non_dep_deduction_eligible", "council_tax_reduction_individual_non_dep_deduction", "council_tax_reduction_non_dep_deduction_exempt"]
    B = ["council_tax_reduction_joint_liability_share", "council_tax_reduction_claimant_benunit", "council_tax_reduction_pensioner", "council_tax_reduction_non_dep_deductions", "simulated_council_tax_reduction_benunit", "is_benefit_unit_non_dependant_for_council_tax_reduction"]
    for i in PICK:
        h, year = every[i], every[i]["year"]
        dated = lambda facts: {k: v if k == "members" else {str(year): v} for k, v in facts.items() if k == "members" or k in known}
        sim = Simulation(situation={"people": {k: dated(v) for k, v in h["people"].items()}, "benunits": {k: dated(v) for k, v in h["units"].items()}, "households": {"h": dated(dict(h["home"], members=list(h["people"])))}})
        from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.council_tax_reduction_joint_liability_share import is_student_excluded_from_council_tax_reduction as ex
        got = {}
        for v in P + B:
            if v in known:
                try:
                    x = np.asarray(sim.calculate(v, year))
                    got[v] = [round(float(y), 2) for y in x]
                except Exception as error:
                    got[v] = repr(error)[:80]
        got["excluded student"] = [int(y) for y in ex(sim.populations["person"], sim.calculate("age", year).period if hasattr(sim.calculate("age", year), "period") else __import__("policyengine_core.periods", fromlist=["period"]).period(year))]
        out[i] = got
    json.dump(out, open(sys.argv[1], "w"))


if __name__ == "__main__":
    run()
