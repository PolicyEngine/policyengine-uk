#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_unit_non_dependant_properties.py policyengine_uk/tests/test_housing_benefit_lha_order_properties.py policyengine_uk/tests/test_lha_freeze.py policyengine_uk/tests/test_non_dependant_by_rent.py policyengine_uk/tests/test_pension_tax_allowance_universal_credit.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_uc_claimant_income_properties.py policyengine_uk/tests/test_uc_deductions.py policyengine_uk/tests/test_uc_employment_expenses.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_lcw_element.py policyengine_uk/tests/test_uc_property_capital.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_uc_state_pension_properties.py policyengine_uk/tests/test_uc_uplift_deductions.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
