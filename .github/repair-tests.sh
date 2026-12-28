#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/reliefs policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/allowances policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/gift_aid.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_gift_aid_charge.py policyengine_uk/tests/test_gift_aid_means_tests.py policyengine_uk/tests/test_gift_aid.py policyengine_uk/tests/test_pension_annual_allowance_properties.py policyengine_uk/tests/test_basic_rate_of_100_percent.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_capital_gains_response_default.py policyengine_uk/tests/test_working_tax_credit_exact_hours.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
