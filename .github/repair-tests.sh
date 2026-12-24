#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/consumption/carbon_tax.yaml policyengine_uk/tests/policy/reforms/scottish_high_value_council_tax/high_value_council_tax.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_growth_index_first_year.py policyengine_uk/tests/test_zz_probe.py policyengine_uk/tests/test_population_shares.py policyengine_uk/tests/test_projection_horizon.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_no_engine_time_randomness.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_uprating_inputs_reach_data.py policyengine_uk/tests/test_stored_household_totals.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_reset_store_history.py policyengine_uk/tests/test_water_uprating.py policyengine_uk/tests/test_multi_year_row_order_property.py policyengine_uk/tests/test_subsample.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
