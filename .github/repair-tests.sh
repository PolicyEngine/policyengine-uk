#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_probe_names.py policyengine_uk/tests/test_weighted_baseline.py policyengine_uk/tests/test_scenario_baseline_parameters.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_ni_metadata_compat.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_reform_inputs_survive_reset.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_state_pension_legal_split.py policyengine_uk/tests/test_capital_gains_projection.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
