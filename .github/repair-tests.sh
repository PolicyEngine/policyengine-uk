#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_simulation_calculate.py policyengine_uk/tests/test_scenario_modifier_inputs.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_parameter_cache_apis.py policyengine_uk/tests/test_warning_filters.py policyengine_uk/tests/test_stored_household_totals.py policyengine_uk/tests/test_council_tax_benefit_moved_by_reform.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
