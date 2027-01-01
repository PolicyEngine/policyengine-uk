#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_award_length.py policyengine_uk/tests/test_child_disability_payment_exemption.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_esa_income_universal_credit_claim_properties.py policyengine_uk/tests/test_ni_pip_loss.py policyengine_uk/tests/test_scottish_uc_childcare_cap_dates.py policyengine_uk/tests/test_uc_afip_housing_contribution_properties.py policyengine_uk/tests/test_uc_claimant_income_properties.py policyengine_uk/tests/test_uc_deductions.py policyengine_uk/tests/test_uc_employment_expenses.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_lcw_element.py policyengine_uk/tests/test_uc_property_capital.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_uc_standard_allowance_uplift.py policyengine_uk/tests/test_uc_unearned_miscellaneous_income_properties.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
