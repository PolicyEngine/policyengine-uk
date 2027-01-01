#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_payments_without_earnings.py policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_carer_trading_reform.py policyengine_uk/tests/test_carers_allowance_mixed_earnings_precision.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_esa_income_pension_age_properties.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_income_support_earnings_disregard_properties.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_pension_age_projection_invariants.py policyengine_uk/tests/test_pension_credit_earnings_disregard_properties.py policyengine_uk/tests/test_pension_credit_late_inputs.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_state_pension_credit_qualifying_age.py policyengine_uk/tests/test_young_carer_grant.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
