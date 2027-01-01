#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_housing_benefit_accommodation_take_up_data_built.py policyengine_uk/tests/test_housing_benefit_income_related_benefit_passport_properties.py policyengine_uk/tests/test_housing_benefit_reported_capital_properties.py policyengine_uk/tests/test_lha_freeze.py policyengine_uk/tests/test_severe_disability_premium_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
