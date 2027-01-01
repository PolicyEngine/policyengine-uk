#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_and_dla_minimum_ages.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py policyengine_uk/tests/test_disable_simulated_benefits_winter_heating.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_pip_activity_descriptors.py policyengine_uk/tests/test_severe_disability_premium_properties.py policyengine_uk/tests/test_uc_childcare_work_condition_properties.py policyengine_uk/tests/test_uc_coronavirus_uplift.py policyengine_uk/tests/test_uc_earnings_thresholds.py policyengine_uk/tests/test_uc_health_element_freeze.py policyengine_uk/tests/test_uc_income_tax_properties.py policyengine_uk/tests/test_uc_non_dep_deduction_dates.py policyengine_uk/tests/test_uc_qualifying_young_person_neutralised_benefits.py policyengine_uk/tests/test_uc_shared_non_dependant_claim_properties.py policyengine_uk/tests/test_uc_transitional_protection.py policyengine_uk/tests/test_unrelated_household_disability_benefits.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
