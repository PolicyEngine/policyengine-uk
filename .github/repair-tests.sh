#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_own_tax_credit_awards.py policyengine_uk/tests/test_ctc_family_element.py policyengine_uk/tests/test_esa_income_universal_credit_claim_properties.py policyengine_uk/tests/test_legacy_benefit_parameters.py policyengine_uk/tests/test_missing_takeup_inputs.py policyengine_uk/tests/test_pension_credit_earnings_disregard_properties.py policyengine_uk/tests/test_pension_credit_late_inputs.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/test_tax_credit_births.py policyengine_uk/tests/test_tax_credits_income_pennies.py policyengine_uk/tests/test_tax_credits_withdrawal_rate.py policyengine_uk/tests/test_uc_reg_60a_working_tax_credit_properties.py policyengine_uk/tests/test_wtc_partner_exception.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
