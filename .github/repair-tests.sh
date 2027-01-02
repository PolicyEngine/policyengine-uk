#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_grace_period.py policyengine_uk/tests/test_esa_income_universal_credit_claim_properties.py policyengine_uk/tests/test_student_income_properties.py policyengine_uk/tests/test_uc_claim_evidence.py policyengine_uk/tests/test_uc_deduction_flag_properties.py policyengine_uk/tests/test_uc_employment_expenses.py policyengine_uk/tests/test_uc_incapacity_income.py policyengine_uk/tests/test_uc_mixed_payroll.py policyengine_uk/tests/test_uc_property_capital_mock.py policyengine_uk/tests/test_uc_resident_parent.py policyengine_uk/tests/test_uc_september_student_reduction.py policyengine_uk/tests/test_uc_unearned_benefits_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
