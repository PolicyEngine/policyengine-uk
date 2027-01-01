#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_childcare_critical_worker_income_limit.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_student_loan_existing_holder_projection.py policyengine_uk/tests/test_uc_health_element_freeze.py policyengine_uk/tests/test_wales_childcare_offer_exact_limit.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_scottish_council_tax_no_resident_discount.py policyengine_uk/tests/test_uc_claimant_elements_properties.py policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_childcare_funding_rates.py policyengine_uk/tests/test_housing_benefit_childcare_properties.py policyengine_uk/tests/test_student_loan_plan_uprating.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
