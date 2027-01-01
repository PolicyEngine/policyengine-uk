#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_gift_aid_means_tests.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_uc_afip_housing_contribution_properties.py policyengine_uk/tests/test_uc_claimant_income_properties.py policyengine_uk/tests/test_uc_deductions.py policyengine_uk/tests/test_uc_employment_expenses.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_lcw_element.py policyengine_uk/tests/test_uc_property_capital.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_uc_standard_allowance_uplift.py policyengine_uk/tests/test_uc_uplift_deductions.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
