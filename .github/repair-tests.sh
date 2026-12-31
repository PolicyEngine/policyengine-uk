#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_ctc_family_element.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_maintenance_loan_from_2016.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py policyengine_uk/tests/test_state_pension_split_refresh.py policyengine_uk/tests/test_student_contribution_sharing.py policyengine_uk/tests/test_tax_credits_income_fractions.py policyengine_uk/tests/test_tax_credits_rounding.py policyengine_uk/tests/test_uc_claim_evidence.py policyengine_uk/tests/test_unrelated_household_disability_benefits.py policyengine_uk/tests/test_working_tax_credit_exact_hours.py policyengine_uk/tests/test_wtc_partner_exception.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
