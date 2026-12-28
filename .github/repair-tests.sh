#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_basic_rate_of_100_percent.py policyengine_uk/tests/test_benefit_cap_and_ctr_pension_age_properties.py policyengine_uk/tests/test_benefit_cap_maternity_allowance_properties.py policyengine_uk/tests/test_benefit_uprating_published.py policyengine_uk/tests/test_child_and_adult_definitions_properties.py policyengine_uk/tests/test_council_tax_benefit_sources.py policyengine_uk/tests/test_council_tax_reduction_hospital_applicant.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_council_tax_reduction_young_person_properties.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_enhanced_disability_premium_properties.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_housing_benefit_segment_masks.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
