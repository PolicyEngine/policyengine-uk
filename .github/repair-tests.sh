#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_late_switches.py policyengine_uk/tests/test_switch_call_orders.py policyengine_uk/tests/test_switch_dates.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_reform_representations.py policyengine_uk/tests/test_structural_reform_periods.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_cps_supplied_marriage_allowance.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
