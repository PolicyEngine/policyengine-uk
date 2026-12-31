#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_housing_benefit_savings_credit_disregard_properties.py policyengine_uk/tests/test_housing_benefit_savings_credit_only_properties.py policyengine_uk/tests/test_pension_credit_blind_child.py policyengine_uk/tests/test_pension_credit_carer_addition_rates.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py policyengine_uk/tests/test_pension_credit_earnings_disregard_properties.py policyengine_uk/tests/test_pension_credit_guarantee_reform_projections.py policyengine_uk/tests/test_pension_credit_housing_costs.py policyengine_uk/tests/test_pension_credit_housing_costs_by_clause.py policyengine_uk/tests/test_pension_credit_housing_deductions.py policyengine_uk/tests/test_pension_credit_income_losses.py policyengine_uk/tests/test_pension_credit_late_inputs.py policyengine_uk/tests/test_pension_credit_notional_class2.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
