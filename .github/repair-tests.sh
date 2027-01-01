#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_observations.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_pension_credit_income_losses.py policyengine_uk/tests/test_qualifying_young_person_terminal_date_properties.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_uc_qualifying_young_person_legacy_closure.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
