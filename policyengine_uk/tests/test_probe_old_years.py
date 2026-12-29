import pytest
from policyengine_uk import Simulation
NAMES = ['maintenance_loan_entitled_to_benefits', 'housing_benefit_special_earnings_disregard_eligible', 'meets_housing_benefit_additional_earnings_disregard_conditions', 'housing_benefit_claimant_has_limited_capability_for_work', 'meets_wtc_childcare_partner_exception', 'num_disabled_claimants_or_partners_for_legacy_benefits', 'uc_individual_disabled_child_element', 'tax_free_childcare_child_age_eligible', 'tax_free_childcare_child_share_of_year', 'council_tax_reduction_pensioner_earnings_disregard', 'council_tax_reduction_premiums', 'council_tax_reduction_applicant_has_limited_capability_for_work', 'council_tax_reduction_working_age_adult_premiums', 'council_tax_reduction_working_age_earnings_disregard', 'disability_premium']
HOMES = {
    "lone": [{"age": 35, "employment_income": 9_000, "hours_worked": 1_040}, {"age": 9, "dla": 1_100}],
    "couple": [{"age": 45, "employment_income": 9_000, "hours_worked": 1_040, "dla": 1_000}, {"age": 44, "sda_reported": 1}, {"age": 9}],
    "pensioner": [{"age": 72, "attendance_allowance": 2_000}],
    "mixed": [{"age": 72}, {"age": 50, "dla": 1_000}],
}
def test_old_years(capsys):
    for year in (2012, 2013, 2014, 2015):
        for region in ("LONDON", "SCOTLAND"):
            for home, adults in HOMES.items():
                people = {f"p{i}": {k: {year: v} for k, v in a.items()} for i, a in enumerate(adults)}
                got = []
                for n in NAMES:
                    s = Simulation(situation={"people": people, "benunits": {"b": {"members": list(people), "would_claim_uc": {year: False}}}, "households": {"h": {"members": list(people), "region": {year: region}, "rent": {year: 5_000}}}})
                    if n not in s.tax_benefit_system.variables:
                        continue
                    try:
                        v = s.calculate(n, year).tolist()
                        got.append(f"{n}={[round(float(x), 2) if not isinstance(x, str) else x for x in v]}")
                    except Exception as e:
                        got.append(f"{n}=STOP {type(e).__name__}")
                with capsys.disabled():
                    for g in got:
                        print(f"OLD|{year}|{region}|{home}|{g}", flush=True)
    pytest.fail("done")
