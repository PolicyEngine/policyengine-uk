#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_mixed_age_couple_properties.py policyengine_uk/tests/test_uc_company_override_properties.py policyengine_uk/tests/test_uc_housing_18_to_21.py policyengine_uk/tests/test_uc_reg_60a_working_tax_credit_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
