#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_esa_takeup_benchmark.py policyengine_uk/tests/test_housing_benefit_accommodation_dates_properties.py policyengine_uk/tests/test_housing_benefit_foster_gap_migration.py policyengine_uk/tests/test_housing_benefit_meal_claimant.py policyengine_uk/tests/test_housing_benefit_protected_allowance_uprating.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
