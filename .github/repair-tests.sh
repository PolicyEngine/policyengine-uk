#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_childcare_critical_worker_income_limit.py policyengine_uk/tests/test_parental_pay_carry.py policyengine_uk/tests/test_student_parent_inputs.py policyengine_uk/tests/test_uc_deductions.py policyengine_uk/tests/test_uc_mixed_periods.py policyengine_uk/tests/test_uc_september_student_reduction.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
