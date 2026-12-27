#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/foster_spare_bedroom.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/foster_gap_assessed_facts.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/housing_benefit_lha_category.yaml policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_housing_benefit_unused_bedrooms.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_child_maintenance_service_rates.py policyengine_uk/tests/test_social_under_occupancy.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
