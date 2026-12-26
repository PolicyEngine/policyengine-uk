#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_late_switches.py policyengine_uk/tests/test_switch_dates.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_scenario_baseline_parameters.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_marriage_allowance_cps_switch.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
