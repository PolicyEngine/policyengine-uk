#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/test_benunit_reported_capital_properties.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_economic_assumption_horizon.py policyengine_uk/tests/test_import_obr_forecasts.py policyengine_uk/tests/test_pension_growth_after_2034.py policyengine_uk/tests/test_rent_uprating.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_stored_household_totals.py policyengine_uk/tests/test_uprating_inputs_reach_data.py policyengine_uk/tests/test_year_specific_inputs_uprating.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
