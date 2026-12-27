#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_crossed_national_insurance_thresholds.py policyengine_uk/tests/test_young_carer_grant.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_parental_pay_eligibility.py policyengine_uk/tests/test_support_for_mortgage_interest_is_not_income.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
