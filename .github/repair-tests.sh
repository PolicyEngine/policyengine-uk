#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_hb_uc_assessment.py policyengine_uk/tests/test_esa_income_non_dependants_simulation.py policyengine_uk/tests/test_housing_benefit_accommodation_take_up_data_built.py policyengine_uk/tests/test_housing_benefit_lha_order_properties.py policyengine_uk/tests/test_housing_benefit_savings_credit_only_properties.py policyengine_uk/tests/test_lha_bedroom_young_people_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
