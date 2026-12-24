#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_removed_unread_benefit_disregard_parameters.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_construction_reform_wrappers.py policyengine_uk/tests/test_from_reform_modifier.py policyengine_uk/tests/test_removed_state_pension_age_parameters.py policyengine_uk/tests/test_scenario_sum_timing.py policyengine_uk/tests/test_scenario_baseline_parameters.py policyengine_uk/tests/test_removed_obr_elasticities_parameter.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
