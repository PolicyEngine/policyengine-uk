import base64, json, random, zlib
import pytest
from policyengine_uk import Simulation

RATES = {2021: (23.7, 60.0, 89.6), 2022: (24.45, 61.85, 92.4), 2023: (26.9, 68.1, 101.75), 2024: (28.7, 72.65, 108.55),
         2025: (29.2, 73.9, 110.4), 2026: (30.3, 76.7, 114.6), 2020: (23.6, 59.7, 89.15), 2016: (21.8, 55.1, 82.3)}
OUT = ["LHA_additional_bedrooms", "uc_non_dep_deductions_renter_exempt", "uc_non_dep_deductions", "uc_housing_costs_element",
       "universal_credit", "housing_benefit", "housing_benefit_severe_disability_premium", "severe_disability_premium",
       "housing_benefit_LHA_additional_bedrooms", "uc_individual_disabled_child_element", "pension_credit", "child_winter_heating_payment",
       "carers_allowance", "carer_support_payment", "household_net_income", "council_tax_reduction", "meets_lha_overnight_care_condition"]


def draw(year, n):
    r = random.Random(3490 * 100 + year)
    P, B, H = {}, {}, {}
    rates = RATES[year]
    for h in range(n):
        reg, brma = r.choice([("SCOTLAND", "LOTHIAN"), ("SCOTLAND", "GREATER_GLASGOW"), ("SCOTLAND", "LOTHIAN"), ("LONDON", "INNER_SOUTH_EAST_LONDON"), ("WALES", "CARDIFF"), ("NORTHERN_IRELAND", "BELFAST")])
        mem = []
        for f in range(r.choice([1, 1, 2])):
            kind = r.choice(["kids", "kids", "couple_kids", "young", "adultchild", "pensioner"])
            ages = {"kids": [34, r.choice([4, 9, 15])] + ([7] if r.random() < .5 else []), "couple_kids": [40, 38, 9, 12],
                    "young": [17], "adultchild": [45, r.choice([18, 24])], "pensioner": [72, 17]}[kind]
            nm = []
            for i, a in enumerate(ages):
                k = f"p{h}_{f}_{i}"
                young = a <= 18
                cat = r.choice(["LOWER", "MIDDLE", "HIGHER", "NONE"]) if young and r.random() < .75 else "NONE"
                dla = r.choice(["LOWER", "MIDDLE", "HIGHER"]) if young and r.random() < .25 else "NONE"
                use = cat if cat != "NONE" else dla
                rate = rates[["LOWER", "MIDDLE", "HIGHER"].index(use)] if use != "NONE" else r.choice(rates)
                amt = r.choice([rate * w for w in (0, 10, 25, 26, 26, 30, 39, 45, 52)] + [(rate - 1) * 26, (rate - 1) * 26 - .01, (rate - 1) * 26 + .01, -40]) if young and r.random() < .85 else 0
                P[k] = {"age": {year: a}, "cdp_care": {year: round(amt, 2)}, "cdp_care_category": {year: cat}, "dla_sc_category": {year: dla},
                        "dla_sc": {year: 0}, "has_non_resident_overnight_carer": {year: young and r.random() < .6},
                        "employment_income": {year: r.choice([0, 0, 7000, 22000]) if a > 18 and a < 66 else 0},
                        "private_pension_income": {year: r.choice([0, 3000]) if a > 34 else 0},
                        "care_hours": {year: 35 if 18 < a < 66 and r.random() < .3 else 0},
                        "cannot_reasonably_share_bedroom_due_to_disability": {year: young and r.random() < .2}}
                nm.append(k)
            B[f"f{h}_{f}"] = {"members": nm, "claims_universal_credit": {year: kind != "pensioner"}, "would_claim_uc": {year: kind != "pensioner"},
                              "would_claim_housing_benefit": {year: True}}
            mem += nm
        H[f"h{h}"] = {"members": mem, "region": {year: reg}, "brma": {year: brma}, "tenure_type": {year: r.choice(["RENT_PRIVATELY", "RENT_PRIVATELY", "RENT_FROM_COUNCIL"])},
                      "rent": {year: r.choice([6000, 14000, 30000])}, "num_bedrooms": {year: 4}}
    return {"people": P, "benunits": B, "households": H}



def test_alone_and_together():
    L = []
    for year in (2022, 2024, 2026):
        s = draw(year, 40)
        for p in s["people"].values():
            for k in ("cdp_care_category", "dla_sc_category"):
                if p[k][year] == "NONE":
                    p.pop(k)
                    if k == "cdp_care_category" and p["age"][year] == 9:
                        p[k] = {year - 1: "LOWER"}
            p.pop("dla_sc")
        homes = {h: H for h, H in s["households"].items() if H["region"][year] == "SCOTLAND"}
        names = [n for H in homes.values() for n in H["members"]]
        fams = {f: F for f, F in s["benunits"].items() if F["members"][0] in names}
        joint = Simulation(situation={"people": {n: s["people"][n] for n in names}, "benunits": fams, "households": homes})
        for v in OUT[:5] + ["housing_benefit"]:
            together = dict(zip(fams, joint.calculate(v, year)))
            for h, H in list(homes.items())[:14]:
                ff = {f: F for f, F in fams.items() if F["members"][0] in H["members"]}
                key = "_solo"
                if key not in H:
                    H[key] = Simulation(situation={"people": {n: s["people"][n] for n in H["members"]}, "benunits": ff, "households": {h: {k: x for k, x in H.items() if k != key}}})
                for f, x in zip(ff, H[key].calculate(v, year)):
                    if abs(float(x) - float(together[f])) > .02:
                        L.append(f"{year} {h} {f} {v}: alone {x} together {together[f]} {[{k: list(z.values())[0] for k, z in s['people'][n].items() if k in ('age','cdp_care','cdp_care_category','dla_sc_category')} for n in ff[f]['members']]}")
        L.append(f"{year}: {len(homes)} homes, new rooms {sum(joint.calculate('LHA_additional_bedrooms', year))}")
    print("\n".join(x[:389] for x in L))
    pytest.fail("table")


def test_tolerance_reform_and_dates():
    kid = {"age": {2026: 9}, "cdp_care": {2026: 1994.20}, "cdp_care_category": {2026: "MIDDLE"}, "has_non_resident_overnight_carer": {2026: True}}
    def go(people, year=2026, reform=None, region="SCOTLAND"):
        s = Simulation(situation={"people": {"a": {"age": {2026: 40}}, **people}, "benunits": {"b": {"members": ["a", *people], "claims_universal_credit": {2026: True}}},
            "households": {"h": {"members": ["a", *people], "region": {2026: region}, "brma": {2026: "LOTHIAN"}, "tenure_type": {2026: "RENT_PRIVATELY"}, "rent": {2026: 30000}, "num_bedrooms": {2026: 4}}}}, reform=reform)
        return [float(s.calculate(v, year).sum()) for v in ("LHA_additional_bedrooms", "uc_housing_costs_element", "universal_credit", "carers_allowance", "uc_individual_disabled_child_element")]
    print("base", go({"k": kid}))
    print("read in 2027 only", go({"k": kid}, year=2027))
    print("tolerance 0", go({"k": kid}, reform={"gov.dwp.disability_premia.top_rate_amount_tolerance": {"2026": 0}}))
    print("two kids", go({"k": kid, "j": {**kid, "age": {2026: 7}}}))
    print("20 weeks CDP after 32 of DLA", go({"k": {**kid, "cdp_care": {2026: 1534.0}, "dla_sc": {2026: 2454.4}}}))
    print("26 CDP after 26 DLA", go({"k": {**kid, "dla_sc": {2026: 1994.2}}}))
    pytest.fail("table")
