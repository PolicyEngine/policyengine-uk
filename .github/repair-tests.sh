#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/consumption/carbon_tax.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/stamp_duty/corporate_sdlt.yaml policyengine_uk/tests/policy/reforms/scottish_high_value_council_tax/high_value_council_tax.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_2693b.py policyengine_uk/tests/test_growth_index_first_year.py policyengine_uk/tests/test_population_shares.py policyengine_uk/tests/test_projection_horizon.py policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_stored_household_totals.py policyengine_uk/tests/test_reset_store_history.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_simulation_dataset_sources.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_rail_usage_uprating.py policyengine_uk/tests/test_weighted_incidence.py policyengine_uk/tests/test_corporate_land_value.py policyengine_uk/tests/test_uprating_inputs_reach_data.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/code_health/test_no_engine_time_randomness.py policyengine_uk/tests/test_uc_tax_free_childcare_choice.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
