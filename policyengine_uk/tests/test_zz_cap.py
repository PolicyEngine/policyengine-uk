from policyengine_uk import Simulation
def test_cap():
    out = []
    for brma, region in (("MAIDSTONE", "SOUTH_EAST"), ("INNER_NORTH_LONDON", "LONDON"), ("OUTER_SOUTH_LONDON", "LONDON")):
        for age in (16, 17):
            for child in (False, True):
                for rent in (21_000, 40_000):
                    y = 2024; p = {"carer": {"age": {y: 40}, "is_household_head": {y: True}, "housing_benefit_reported": {y: 1}}, "yp": {"age": {y: age}, "current_education": {y: "UPPER_SECONDARY"}, "is_looked_after_by_local_authority": {y: True}, "is_excluded_from_benefits_under_leaving_care_act": {y: True}}}
                    if child: p["kid"] = {"age": {y: 5}, "is_looked_after_by_local_authority": {y: True}}
                    s = Simulation(situation={"people": p, "benunits": {"f": {"members": list(p), "claims_universal_credit": {y: False}, "would_claim_IS": {y: True}}}, "households": {"h": {"members": list(p), "rent": {y: rent}, "tenure_type": {y: "RENT_PRIVATELY"}, "brma": {y: brma}, "region": {y: region}}}})
                    c = lambda v: round(float(s.calculate(v, y).sum()), 2)
                    out.append(f"Error: HOME {brma} {age} child5={child} rent={rent} HB={c('housing_benefit')} rooms={c('housing_benefit_LHA_allowed_bedrooms')} single={c('is_housing_benefit_benefit_cap_single_claimant_rate')} IS={c('income_support')}")
    print("\n".join(out)); raise AssertionError("HOMES")
