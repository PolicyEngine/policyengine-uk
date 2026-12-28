"""Made-up homes, with and without the Guardian's Allowance entries. usage: zz_own_homes.py MODE HOMES OUT LOW HIGH"""
import json
import sys

OUT = """guardians_allowance universal_credit uc_benefit_cap_reduction_after_floor universal_credit_pre_benefit_cap
northern_ireland_benefit_cap_payment housing_benefit housing_benefit_pre_benefit_cap housing_benefit_benefit_cap_reduction
council_tax_benefit wales_childcare_offer pension_credit child_benefit income_support tax_credits child_tax_credit working_tax_credit
income_tax CB_HITC national_insurance state_pension carers_allowance esa_income jsa_income winter_fuel_allowance adjusted_net_income
council_tax domestic_rates household_benefits household_tax hbai_benefits household_net_income
hbai_household_net_income gov_spending gov_balance tax_free_childcare free_school_meals scottish_child_payment warm_home_discount
cost_of_living_support_payment household_market_income in_poverty targeted_childcare_entitlement extended_childcare_entitlement
best_start_foods healthy_start_vouchers miscellaneous_income council_tax_reduction_applicable_income council_tax_reduction_maximum_eligible_liability uc_earned_income uc_income_reduction""".split()


def situation(year, chosen, on, direct):
    s = {"people": {}, "benunits": {}, "households": {}}
    for n, h in chosen:
        ga = {(f, i): v for f, i, *v in h["ga"]}
        everyone = []
        for f, fam in enumerate(h["fams"]):
            names = []
            for i, p in enumerate(fam["adults"] + fam["kids"]):
                v = {**p, "is_claimant_or_partner": i < len(fam["adults"])}
                if f == i == 0:
                    v["is_household_head"] = True
                if on:
                    e = ga.get((f, i))
                    if e and direct:
                        v.update(is_entitled_to_guardians_allowance=e[0])
                    elif e:
                        v.update(is_entitled_to_guardians_allowance=e[0], guardians_allowance_full_rate_child_weeks=e[1])
                    if direct:
                        v["guardians_allowance"] = e[2] if e else 0
                name = f"p{n}_{f}_{i}"
                names.append(name)
                s["people"][name] = {k: {year: x} for k, x in v.items()}
            unit = {"would_claim_council_tax_reduction": True, "would_claim_child_benefit": True, **fam["unit"]}
            s["benunits"][f"b{n}_{f}"] = {"members": names, **{k: {year: x} for k, x in unit.items()}}
            everyone += names
        home = {"region": h["region"], "council_tax": 0 if h["region"] == "NORTHERN_IRELAND" else 1_800, "rent": h["rent"], "tenure_type": "RENT_FROM_COUNCIL" if h["rent"] else "OWNED_OUTRIGHT", "savings": 0, **h["home"]}
        s["households"][f"h{n}"] = {"members": everyone, **{k: {year: x} for k, x in home.items()}}
    return s


def main(mode, homes, out, low, high):
    import policyengine_uk
    from policyengine_uk import Simulation

    hs = list(enumerate(json.load(open(homes))))[int(low) : int(high)]
    res = {"_file": policyengine_uk.__file__, "_index": {}, "_missing": []}
    for year, direct in sorted({(h["year"], h["direct"]) for _, h in hs}):
        chosen = [(n, h) for n, h in hs if (h["year"], h["direct"]) == (year, direct)]
        sim = Simulation(situation=situation(year, chosen, mode == "on", direct))
        p = sim.tax_benefit_system.parameters
        res["_index"][year] = float(p.gov.benefit_uprating_cpi(f"{year}-01-01"))
        for v in OUT:
            if v not in sim.tax_benefit_system.variables:
                res["_missing"].append(v)
                values = [0.0] * len(chosen)
            else:
                values = sim.calculate(v, year, map_to="household").tolist()
            for (n, _), x in zip(chosen, values):
                res.setdefault(str(n), {})[v] = float(x)
    res["_missing"] = sorted(set(res["_missing"]))
    json.dump(res, open(out, "w"))


if __name__ == "__main__":
    main(*sys.argv[1:])
