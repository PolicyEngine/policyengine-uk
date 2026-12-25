#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_ni_class_1_age_properties.py policyengine_uk/tests/test_capital_share_components.py policyengine_uk/tests/test_corporate_land_value.py policyengine_uk/tests/test_capital_gains_response_default.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_minimum_wage_rates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
