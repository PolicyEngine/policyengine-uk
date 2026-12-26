#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_older_errors_3696.py policyengine_uk/tests/test_student_loan_tax_return.py policyengine_uk/tests/test_plan_2_higher_interest_threshold.py policyengine_uk/tests/test_student_loan_interest_published.py policyengine_uk/tests/code_health/test_variables.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
