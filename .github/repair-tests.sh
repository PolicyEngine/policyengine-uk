#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_war_widows_pension.py policyengine_uk/tests/test_widowed_parents_allowance.py policyengine_uk/tests/test_afip_uprating.py policyengine_uk/tests/test_heating_fuel_inputs.py policyengine_uk/tests/test_road_fuel_volume_uprating.py policyengine_uk/tests/test_triple_lock_statutory_inputs.py policyengine_uk/tests/test_long_run_joins.py policyengine_uk/tests/test_stored_birthday_projection.py policyengine_uk/tests/test_stored_household_totals.py policyengine_uk/tests/test_ni_threshold_freeze.py policyengine_uk/tests/test_scottish_benefit_uprating.py policyengine_uk/tests/test_bus_fare_parameters.py policyengine_uk/tests/test_import_obr_forecasts.py policyengine_uk/tests/test_rail_fare_index.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
