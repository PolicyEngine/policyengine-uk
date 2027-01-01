#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_report_year.py policyengine_uk/tests/test_housing_benefit_savings_credit_disregard_properties.py policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py policyengine_uk/tests/test_savings_credit_threshold_projection.py policyengine_uk/tests/test_unrelated_household_disability_benefits.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_pension_credit_carer_addition_rates.py policyengine_uk/tests/test_pension_index_ends_on_its_own_year.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_state_pension_deferral.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_pension_credit_statutory_pay_properties.py policyengine_uk/tests/test_state_pension_components.py policyengine_uk/tests/test_unrelated_household_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
