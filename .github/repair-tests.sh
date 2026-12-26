#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_overlapping_benefits_properties.py policyengine_uk/tests/test_company_car_benefit.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_salary_sacrifice_ni_only.py policyengine_uk/tests/test_student_loan_existing_holder_projection.py policyengine_uk/tests/test_student_loan_plan_uprating.py policyengine_uk/tests/test_student_loan_thresholds_from_2027.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_student_loan_tax_return.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
