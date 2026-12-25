#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_coronavirus_uplift.py policyengine_uk/tests/test_uc_taper_and_work_allowance_2021.py policyengine_uk/tests/test_uc_standard_allowance_uplift.py policyengine_uk/tests/test_uc_first_reclaim.py policyengine_uk/tests/test_uc_work_allowances_before_april_2016.py policyengine_uk/tests/test_uc_initial_transitional_element.py policyengine_uk/tests/test_uc_transitional_protection.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_parameters_have_references.py policyengine_uk/tests/code_health/test_cached_arrays_not_written_in_place.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
