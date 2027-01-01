#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_pension_credit_income_losses.py policyengine_uk/tests/test_removed_state_pension_age_parameters.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_category_d_state_pension.py policyengine_uk/tests/test_pension_annual_allowance_taper.py policyengine_uk/tests/test_pension_credit_widowed_parents_allowance_properties.py policyengine_uk/tests/test_state_pension_no_split.py policyengine_uk/tests/test_pension_observations.py policyengine_uk/tests/test_housing_benefit_pension_age_properties.py policyengine_uk/tests/test_pension_credit_notional_class2.py policyengine_uk/tests/test_savings_credit_only_receipt_properties.py policyengine_uk/tests/test_uc_state_pension_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
