#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_september_reuse.py policyengine_uk/tests/test_childcare_costs_of_much_younger_partner.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_pensioner_cost_of_living_payment.py policyengine_uk/tests/test_uc_afip_housing_contribution_properties.py policyengine_uk/tests/test_uc_company_owner_properties.py policyengine_uk/tests/test_uc_employed_earnings_parental_pay.py policyengine_uk/tests/test_uc_housing_18_to_21.py policyengine_uk/tests/test_uc_minimum_income_floor_properties.py policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_uc_state_pension_properties.py policyengine_uk/tests/test_uc_work_related_groups_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
