#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_householder_rent_facts_data.py policyengine_uk/tests/test_household_head_agreement_properties.py policyengine_uk/tests/test_housing_benefit_accommodation_dates_properties.py policyengine_uk/tests/test_housing_benefit_capital_threshold_history.py policyengine_uk/tests/test_housing_benefit_guarantee_credit_passport_properties.py policyengine_uk/tests/test_housing_benefit_lha_order_properties.py policyengine_uk/tests/test_housing_benefit_minimum_joint_tenants.py policyengine_uk/tests/test_housing_benefit_non_dep_history.py policyengine_uk/tests/test_housing_benefit_reported_capital_properties.py policyengine_uk/tests/test_housing_benefit_unused_bedrooms.py policyengine_uk/tests/test_lha_uc_maximum.py policyengine_uk/tests/test_hbai_housing_costs_properties.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_stored_household_totals.py policyengine_uk/tests/test_uc_afip_housing_contribution_properties.py policyengine_uk/tests/test_support_for_mortgage_interest_owners.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
