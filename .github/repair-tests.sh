#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_council_tax_reduction_applicant_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_housing_benefit_accommodation_dates_properties.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_housing_benefit_protected_allowance_uprating.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
