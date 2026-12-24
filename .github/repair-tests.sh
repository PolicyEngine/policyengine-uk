#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_adopted_populations_baseline.py policyengine_uk/tests/test_adopted_populations_export.py policyengine_uk/tests/test_adopted_populations_rebalancing.py policyengine_uk/tests/test_later_inputs_reach_health_element.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_capital_gains_projection.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_state_pension_dataset_years.py policyengine_uk/tests/test_stored_draw_input_source.py policyengine_uk/tests/test_trading_allowance_claim_status_data_year.py policyengine_uk/tests/test_uc_health_draw.py policyengine_uk/tests/test_uc_rebalancing.py policyengine_uk/tests/test_measurement_branches.py policyengine_uk/tests/test_dependency_contributions.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_no_engine_time_randomness.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
