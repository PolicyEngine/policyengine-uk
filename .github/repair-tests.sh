#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_credit_exceptions.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_pension_credit_housing_deductions.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/test_state_pension_reported_weeks.py policyengine_uk/tests/test_uc_qualifying_young_person_existing_benefits_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
