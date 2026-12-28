#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/student_loans policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits_state_pension_step_one.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_esa_permitted_work_exact_limit.py policyengine_uk/tests/test_esa_permitted_work_nlw_reforms.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_payee_of_couple.py policyengine_uk/tests/test_payee_support_component.py policyengine_uk/tests/test_student_loan_balance_uprating.py policyengine_uk/tests/test_student_loan_existing_holder_projection.py policyengine_uk/tests/test_student_loan_interest_published.py policyengine_uk/tests/test_student_loan_plan_uprating.py policyengine_uk/tests/test_student_loan_repayment_income.py policyengine_uk/tests/test_student_loan_tax_return.py policyengine_uk/tests/test_student_loan_thresholds_from_2027.py policyengine_uk/tests/test_student_loan_unearned_income.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_year_specific_inputs_uprating.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
