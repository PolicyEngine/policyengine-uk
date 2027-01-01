#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_construction_reform_wrappers.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_from_reform_modifier.py policyengine_uk/tests/test_process_time_reforms.py policyengine_uk/tests/test_reform_inputs_survive_reset.py policyengine_uk/tests/test_uc_health_element_freeze.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
