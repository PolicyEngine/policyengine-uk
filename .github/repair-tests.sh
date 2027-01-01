#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_tax_allowance_universal_credit.py policyengine_uk/tests/test_road_fuel_volume_uprating.py policyengine_uk/tests/test_state_pension_legal_split.py policyengine_uk/tests/test_student_loan_balance_uprating.py policyengine_uk/tests/test_uc_state_pension_properties.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_pension_credit_statutory_pay_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
