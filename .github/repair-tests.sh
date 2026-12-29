#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_household_input_comparisons.py policyengine_uk/tests/test_best_start_grant_early_years.py policyengine_uk/tests/test_uc_incapacity_income.py policyengine_uk/tests/test_guardians_allowance_part_year.py policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_current_education_order.py policyengine_uk/tests/test_social_under_occupancy.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
