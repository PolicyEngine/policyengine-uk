#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pip_activity_points.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pip_points.yaml policyengine_uk/tests/policy/baseline/gov/dwp/enhanced_disability_premium.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pip_activity_descriptors.py policyengine_uk/tests/test_pip_points_mixed_people.py policyengine_uk/tests/test_stored_draw_consumers.py policyengine_uk/tests/test_stored_draw_input_source.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_reform_inputs_survive_reset.py policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py policyengine_uk/tests/code_health/test_docs_toc.py policyengine_uk/tests/code_health/test_input_variable_definitions.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_aggregation_lists.py policyengine_uk/tests/code_health/test_stored_draw_reads.py policyengine_uk/tests/code_health/test_formulas_do_not_read_the_clock.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/code_health/test_test_module_caches_released.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
