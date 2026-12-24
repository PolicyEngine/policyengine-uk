#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_state_pension_components.py policyengine_uk/tests/test_pension_credit_guarantee_reform_projections.py policyengine_uk/tests/test_triple_lock_properties.py policyengine_uk/tests/test_process_time_reforms.py::test_the_minimum_rate_moves_the_triple_lock_and_the_state_pension policyengine_uk/tests/test_process_time_reforms.py::test_earnings_growth_sets_the_next_aprils_triple_lock_by_its_rule policyengine_uk/tests/test_process_time_reforms.py::test_a_triple_lock_rate_set_by_reform_uprates_the_state_pension policyengine_uk/tests/test_process_time_reforms.py::test_generated_parameters_are_the_series_processing_builds ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
