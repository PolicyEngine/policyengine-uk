#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py policyengine_uk/tests/test_pension_credit_reported_capital_properties.py policyengine_uk/tests/test_pension_credit_statutory_pay_properties.py policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_pension_credit_war_pension_properties.py policyengine_uk/tests/test_pension_credit_widowed_parents_allowance_properties.py policyengine_uk/tests/test_pension_credit_young_person_income_support.py policyengine_uk/tests/test_savings_credit_boundary.py policyengine_uk/tests/test_savings_credit_eligibility.py policyengine_uk/tests/test_savings_credit_only_receipt_properties.py policyengine_uk/tests/test_savings_credit_threshold_projection.py policyengine_uk/tests/test_state_pension_credit_qualifying_age.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
