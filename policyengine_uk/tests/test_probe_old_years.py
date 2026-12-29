import pytest
from policyengine_uk import Simulation
NAMES = ['maintenance_loan_entitled_to_benefits', 'housing_benefit_special_earnings_disregard_eligible', 'meets_housing_benefit_additional_earnings_disregard_conditions', 'housing_benefit_claimant_has_limited_capability_for_work', 'meets_wtc_childcare_partner_exception', 'num_disabled_claimants_or_partners_for_legacy_benefits', 'uc_individual_disabled_child_element', 'tax_free_childcare_child_age_eligible', 'tax_free_childcare_child_share_of_year', 'council_tax_reduction_pensioner_earnings_disregard', 'council_tax_reduction_premiums', 'council_tax_reduction_applicant_has_limited_capability_for_work', 'council_tax_reduction_working_age_adult_premiums', 'council_tax_reduction_working_age_earnings_disregard', 'disability_premium']
HOMES = {
    "lone": [{"age": 35, "employment_income": 9_000, "hours_worked": 1_040}, {"age": 9, "dla": 1_100}],
    "couple": [{"age": 45, "employment_income": 9_000, "hours_worked": 1_040, "dla": 1_000}, {"age": 44, "sda_reported": 1}, {"age": 9}],
    "pensioner": [{"age": 72, "attendance_allowance": 2_000}],
    "mixed": [{"age": 72}, {"age": 50, "dla": 1_000}],
}
@pytest.mark.parametrize("year", [2012, 2013, 2014, 2015])
def test_old_years(year):
    people, units, homes = {}, {}, {}
    for region in ("LONDON", "SCOTLAND"):
        for home, adults in HOMES.items():
            ids = [f"{home}_{region}_{i}" for i in range(len(adults))]
            for i, a in zip(ids, adults):
                people[i] = {k: {year: v} for k, v in a.items()}
            units[f"b_{home}_{region}"] = {"members": ids, "would_claim_uc": {year: False}}
            homes[f"h_{home}_{region}"] = {"members": ids, "region": {year: region}, "rent": {year: 5_000}}
    out = []
    for n in NAMES:
        s = Simulation(situation={"people": people, "benunits": units, "households": homes})
        if n not in s.tax_benefit_system.variables:
            continue
        try:
            got = [x if isinstance(x, str) else round(float(x), 2) for x in s.calculate(n, year).tolist()]
        except Exception as e:
            got = f"STOP {type(e).__name__}"
        out.append(f"OLD|{year}|{n}|{got}")
    pytest.fail("\n".join(out))
