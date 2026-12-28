#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_pension_tax_allowance_universal_credit.py policyengine_uk/tests/test_property_income_properties.py policyengine_uk/tests/test_reform_representations.py policyengine_uk/tests/test_reset_store_history.py policyengine_uk/tests/test_severe_disability_addition_properties.py policyengine_uk/tests/test_social_under_occupancy.py policyengine_uk/tests/test_state_pension_components.py policyengine_uk/tests/test_state_pension_subset.py policyengine_uk/tests/test_structural_reform_periods.py policyengine_uk/tests/test_tax_credits_income_pennies.py policyengine_uk/tests/test_triple_lock_statutory_inputs.py policyengine_uk/tests/test_uc_earnings_deductions_properties.py policyengine_uk/tests/test_uc_first_reclaim.py policyengine_uk/tests/test_uc_state_pension_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
