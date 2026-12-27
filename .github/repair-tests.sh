#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_aggregation_lists.py policyengine_uk/tests/code_health/test_benefit_cap_lists_unique.py policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py policyengine_uk/tests/code_health/test_formulas_do_not_read_the_clock.py policyengine_uk/tests/code_health/test_household_benefits_in_government_spending.py policyengine_uk/tests/code_health/test_household_income_lists.py policyengine_uk/tests/code_health/test_labour_supply_parameters_are_read.py policyengine_uk/tests/code_health/test_no_core_public_api_functions.py policyengine_uk/tests/code_health/test_no_engine_time_randomness.py policyengine_uk/tests/code_health/test_no_generic_child_adult_flags.py policyengine_uk/tests/code_health/test_simulation_methods_defined_once.py policyengine_uk/tests/code_health/test_stored_draw_reads.py policyengine_uk/tests/code_health/test_test_module_caches_released.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/code_health/test_variables.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
