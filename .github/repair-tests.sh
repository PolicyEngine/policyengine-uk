#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_and_ctr_pension_age_properties.py policyengine_uk/tests/test_carer_overlapping_benefits_properties.py policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_hb_esa_claims.py policyengine_uk/tests/test_housing_benefit_pension_age_properties.py policyengine_uk/tests/test_income_support_gate_reads_claimant_or_partner_awards.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_pension_credit_carer_addition_rates.py policyengine_uk/tests/test_pension_credit_housing_costs_by_clause.py policyengine_uk/tests/test_pension_credit_reported_capital_properties.py policyengine_uk/tests/test_pension_credit_widowed_parents_allowance_properties.py policyengine_uk/tests/test_scottish_carer_supplement_award_weeks_properties.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
