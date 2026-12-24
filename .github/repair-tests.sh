#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_docs_toc.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_input_variable_definitions.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/code_health/test_aggregation_lists.py policyengine_uk/tests/code_health/test_household_income_lists.py policyengine_uk/tests/code_health/test_no_generic_child_adult_flags.py policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/test_variable_units.py policyengine_uk/tests/test_variable_code_sharing.py policyengine_uk/tests/test_variable_module_release.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
