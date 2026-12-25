#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_look_isa.py policyengine_uk/tests/test_isa_accounting.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_isa_income_contract.py policyengine_uk/tests/test_isa_income_consumers.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_growth_index_first_year.py policyengine_uk/tests/code_health/test_uprating_declarations.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
