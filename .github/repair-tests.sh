#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/reforms/scp_baby_bonus policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/charges/child_benefit_hitc.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_late_switches.py policyengine_uk/tests/test_switch_dates.py policyengine_uk/tests/test_scenario_baseline_parameters.py policyengine_uk/tests/test_scenario_modifier_inputs.py policyengine_uk/tests/test_scenario_sum_timing.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_scottish_child_payment_baby_bonus.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
