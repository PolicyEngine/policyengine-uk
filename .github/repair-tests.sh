#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_basic_rate_of_100_percent.py policyengine_uk/tests/test_crossed_national_insurance_thresholds.py policyengine_uk/tests/test_household_child_benefit_charge_families.py policyengine_uk/tests/test_marriage_allowance_rounding_increment.py policyengine_uk/tests/test_zero_tariff_income_step.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
