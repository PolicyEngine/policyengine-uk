#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_two_singles_in_one_benefit_unit.py policyengine_uk/tests/test_claimant_or_partner_awards_entered_directly.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_marriage_allowance_cps_switch.py policyengine_uk/tests/test_marriage_allowance_tax_reduction_properties.py policyengine_uk/tests/test_removed_marriage_allowance_eligible_bands_parameter.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_uc_claimant_income_properties.py policyengine_uk/tests/test_uc_deductions.py policyengine_uk/tests/test_uc_employment_expenses.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_lcw_element.py policyengine_uk/tests/test_uc_property_capital.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_uc_standard_allowance_uplift.py policyengine_uk/tests/test_uc_unearned_miscellaneous_income_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
