#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_household_child_benefit_charge_families.py policyengine_uk/tests/test_pension_credit_reported_capital_properties.py policyengine_uk/tests/test_child_benefit_charge_rounding_properties.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_marriage_allowance_cps_switch.py policyengine_uk/tests/test_scottish_child_payment_baby_bonus.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_reform_representations.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
