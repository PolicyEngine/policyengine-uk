#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_claimant_or_partner_awards_entered_directly.py policyengine_uk/tests/test_entered_directly_lifecycle.py policyengine_uk/tests/test_maintenance_loan_at_parents_home.py policyengine_uk/tests/test_maintenance_loan_parent_evidence.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_state_pension_split_type.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_uc_claimant_income_properties.py policyengine_uk/tests/test_unrelated_household_inputs.py policyengine_uk/tests/test_wtc_claim_history.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
