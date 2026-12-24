#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_test_module_caches_released.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_input_variable_definitions.py policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py policyengine_uk/tests/code_health/test_simulation_methods_defined_once.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_docs_toc.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_dataframe_dataset.py policyengine_uk/tests/test_input_dataframe_data_year.py policyengine_uk/tests/test_simulation_dataset_sources.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_program_registry.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_stored_draw_core_route.py policyengine_uk/tests/test_school_travel_saved_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
