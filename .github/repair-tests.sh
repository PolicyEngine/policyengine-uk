#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/isa/isa_income.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_isa_accounting.py policyengine_uk/tests/test_isa_income_contract.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_isa_income_consumers.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_zz_look.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/code_health/test_uprating_declarations.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
