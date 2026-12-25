#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_reform_representations.py policyengine_uk/tests/test_from_reform_modifier.py policyengine_uk/tests/test_marriage_allowance_cps_switch.py policyengine_uk/tests/test_construction_reform_wrappers.py policyengine_uk/tests/test_child_benefit_charge_rounding_properties.py policyengine_uk/tests/test_scenario_sum_timing.py policyengine_uk/tests/test_reform_inputs_survive_reset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
