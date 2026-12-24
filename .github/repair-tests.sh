#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_probe.py policyengine_uk/tests/test_removed_unread_benefit_disregard_parameters.py policyengine_uk/tests/test_removed_universal_credit_rollout_rate_parameter.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_weighted_baseline.py policyengine_uk/tests/test_scenario_baseline_parameters.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_ni_metadata_compat.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
