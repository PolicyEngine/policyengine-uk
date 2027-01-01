#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cps_supplied_marriage_allowance.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_housing_benefit_family_premium_properties.py policyengine_uk/tests/test_housing_benefit_lha_order_properties.py policyengine_uk/tests/test_housing_benefit_pension_age_properties.py policyengine_uk/tests/test_housing_benefit_specified_accommodation_disregard_properties.py policyengine_uk/tests/test_income_support_direct_inputs.py policyengine_uk/tests/test_income_support_spousal_maintenance.py policyengine_uk/tests/test_marriage_allowance_election_reforms.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
