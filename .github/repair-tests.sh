#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_gain_to_work_repeats.py policyengine_uk/tests/test_uc_debt_deductions_after_an_edit.py policyengine_uk/tests/test_current_law_reads.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_labour_supply_dynamics_properties.py policyengine_uk/tests/test_participation_earnings_quintile.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_uc_deductions.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
