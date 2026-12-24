#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_prepared_baseline.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_weighted_baseline.py policyengine_uk/tests/test_missing_takeup_inputs.py policyengine_uk/tests/test_scenario_baseline_parameters.py policyengine_uk/tests/code_health/test_simulation_methods_defined_once.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_no_engine_time_randomness.py policyengine_uk/tests/code_health/test_stored_draw_reads.py policyengine_uk/tests/code_health/test_formulas_do_not_read_the_clock.py policyengine_uk/tests/code_health/test_docs_toc.py policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
