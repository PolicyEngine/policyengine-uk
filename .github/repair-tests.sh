#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/working_age_hospital_severe_disability_premium.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/london_hospital_disability_premium.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_council_tax_reduction_applicant_properties.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_council_tax_reduction_devolved_working_age_properties.py policyengine_uk/tests/test_council_tax_reduction_prescribed_benefits_properties.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_housing_benefit_pension_age_cohorts.py policyengine_uk/tests/test_london_ctr_earnings_disregard.py policyengine_uk/tests/test_severe_disability_addition_properties.py policyengine_uk/tests/test_severe_disability_premium_properties.py policyengine_uk/tests/test_uc_carer_element_award_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
