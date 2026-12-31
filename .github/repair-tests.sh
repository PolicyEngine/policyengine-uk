#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_bsp_dataset_projection.py policyengine_uk/tests/test_council_tax_uprating.py policyengine_uk/tests/test_employment_income_tax_paid_projection.py policyengine_uk/tests/test_gov_spending_properties.py policyengine_uk/tests/test_housing_benefit_protected_allowance_uprating.py policyengine_uk/tests/test_non_dependant_population_consistent_total.py policyengine_uk/tests/test_pension_growth_after_2034.py policyengine_uk/tests/test_rail_usage_uprating.py policyengine_uk/tests/test_savings_credit_threshold_projection.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_student_loan_balance_uprating.py policyengine_uk/tests/test_uprating_inputs_reach_data.py policyengine_uk/tests/test_year_specific_inputs_uprating.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
