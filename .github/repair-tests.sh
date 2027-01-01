#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_housing_benefit_foster_gap_migration.py policyengine_uk/tests/test_jsa_assessed_weeks_across_years.py policyengine_uk/tests/test_council_esa_components.py policyengine_uk/tests/test_housing_benefit_guarantee_credit_passport_properties.py policyengine_uk/tests/test_jsa_contrib_rate_labels.py policyengine_uk/tests/test_benefit_cap_reduction_applied_properties.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_income_support_eligibility_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
