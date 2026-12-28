#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pip_activity_points.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pip_activity_descriptors.py policyengine_uk/tests/test_pip_points_mixed_people.py policyengine_uk/tests/test_car_ved_reduction.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_program_registry.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
