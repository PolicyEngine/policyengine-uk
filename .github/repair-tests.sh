#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/reforms/cps/marriage_tax_reforms.yaml policyengine_uk/tests/policy/reforms/scp_baby_bonus/scottish_child_payment_baby_bonus.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_late_switches.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_marriage_allowance_cps_switch.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_reform_representations.py policyengine_uk/tests/test_scenario_baseline_parameters.py policyengine_uk/tests/test_scottish_child_payment_baby_bonus.py policyengine_uk/tests/test_disable_simulated_benefits.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
