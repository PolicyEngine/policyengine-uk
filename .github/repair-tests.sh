#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/charges policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_direct_modifier_inputs.py policyengine_uk/tests/test_process_time_reforms.py policyengine_uk/tests/test_student_loan_plan_uprating.py policyengine_uk/tests/test_bsp_dataset_projection.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_unused_annual_allowance_projection.py policyengine_uk/tests/test_capital_gains_projection.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
