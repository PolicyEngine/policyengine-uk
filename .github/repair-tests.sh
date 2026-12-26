#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_entity_contract.py policyengine_uk/tests/test_stored_draw_consumers.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_statutory_paternity_pay_income_tax_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
