#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carried_interest_trading_income.py policyengine_uk/tests/test_gain_to_work_repeats.py policyengine_uk/tests/test_labour_supply_couples.py policyengine_uk/tests/test_participation_correctness.py policyengine_uk/tests/test_participation_wage_imputation.py policyengine_uk/tests/test_uc_deduction_flag_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
