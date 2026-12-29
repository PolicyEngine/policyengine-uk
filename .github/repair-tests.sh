#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_parental_pay_carry.py policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_gift_aid_charge.py policyengine_uk/tests/test_starting_rate_relief_at_source.py policyengine_uk/tests/test_student_loan_tax_return.py policyengine_uk/tests/test_entered_couple_age_gap.py policyengine_uk/tests/test_current_education_order.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
