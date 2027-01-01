#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_maintenance_loan_own_pay.py policyengine_uk/tests/test_student_grant_review.py policyengine_uk/tests/test_choices_between_equals_order.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_maintenance_loan_care_leavers.py policyengine_uk/tests/test_maintenance_loan_proxies.py policyengine_uk/tests/test_scottish_student_rebate.py policyengine_uk/tests/test_student_loan_balance_uprating.py policyengine_uk/tests/test_student_loan_plan_uprating.py policyengine_uk/tests/test_student_loan_thresholds_from_2027.py policyengine_uk/tests/test_student_parent_inputs.py policyengine_uk/tests/test_travel_grant_paid_once.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
