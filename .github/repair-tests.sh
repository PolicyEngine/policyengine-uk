#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit/protected_health_element_later_years.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_no_engine_time_randomness.py policyengine_uk/tests/test_contributory_esa_assessed_award.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_from_reform_modifier.py policyengine_uk/tests/test_protected_health_element_later_years.py policyengine_uk/tests/test_stored_draw_core_route.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_uc_health_element_after_freeze.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_transitional_protection.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
