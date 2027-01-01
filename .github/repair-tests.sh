#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_tax_credit_school_leaver_routes_properties.py policyengine_uk/tests/test_ctc_family_element.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_legacy_benefit_parameters.py policyengine_uk/tests/test_legacy_closure_scope.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_tax_credits_automatic_award_identity.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_uc_claimant_elements_properties.py policyengine_uk/tests/test_uc_qualifying_young_person_legacy_closure.py policyengine_uk/tests/test_unrelated_household_formulas.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py policyengine_uk/tests/test_wtc_disabled_worker.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
