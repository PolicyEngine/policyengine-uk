#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_independent_students_at_parents_home.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_exact_limits_hold.py policyengine_uk/tests/test_foster_childcare_grant.py policyengine_uk/tests/test_award_boundaries.py policyengine_uk/tests/test_carried_interest_trading_income.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
