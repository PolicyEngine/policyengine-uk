#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_claimant_or_partner_documentation.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_mixed_age_couple_properties.py policyengine_uk/tests/test_scottish_uc_childcare_cap_dates.py policyengine_uk/tests/test_uc_childcare_charges.py policyengine_uk/tests/test_uc_company_override_properties.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_uc_first_reclaim.py policyengine_uk/tests/test_uc_housing_18_to_21.py policyengine_uk/tests/test_uc_legacy_closure_properties.py policyengine_uk/tests/test_uc_property_capital_mock.py policyengine_uk/tests/test_uc_reg_60a_working_tax_credit_properties.py policyengine_uk/tests/test_uc_state_pension_properties.py policyengine_uk/tests/test_uc_uplift_deductions.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
