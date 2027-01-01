#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_tax_credit_birth_reductions.py policyengine_uk/tests/test_child_tax_credit_school_leaver_routes_properties.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_tax_credits_automatic_award_identity.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_uc_reg_60a_working_tax_credit_properties.py policyengine_uk/tests/test_unrelated_household_inputs.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
