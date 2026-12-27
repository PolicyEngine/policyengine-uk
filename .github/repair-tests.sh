#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/benefits_in_kind/benefits_in_kind_interactions.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/deductions/payroll_giving.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/student_loans/plan_5_repayment_start.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/student_loans/student_loan_interest_rate.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/student_loans/student_loan_repayment.yaml policyengine_uk/tests/code_health -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
