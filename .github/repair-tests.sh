#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe/maintenance_loans/maintenance_loan.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_independent_students_at_parents_home.py policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_maintenance_loan_at_60.py policyengine_uk/tests/test_maintenance_loan_at_parents_home.py policyengine_uk/tests/test_maintenance_loan_care_leavers.py policyengine_uk/tests/test_maintenance_loan_from_2016.py policyengine_uk/tests/test_maintenance_loan_own_pay.py policyengine_uk/tests/test_maintenance_loan_parent_evidence.py policyengine_uk/tests/test_student_residual_income.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
