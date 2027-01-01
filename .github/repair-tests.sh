#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_student_loan_repayment_income.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_parental_pay_carry.py policyengine_uk/tests/test_property_income_rate_reforms.py policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/test_student_loan_interest_published.py policyengine_uk/tests/test_student_loan_unearned_income.py policyengine_uk/tests/test_uc_property_capital.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
