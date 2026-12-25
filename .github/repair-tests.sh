#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_dependency_contributions.py policyengine_uk/tests/test_input_records.py -k '(only_with_the_zero and same and calculated) or supplies_the_amount or on_a_branch_it_removes or test_a_fallback or add_and_divide or stored_whole or runs_again or name_was_taken or gets_no_contribution or abolished_with or employee_on_30000 or neutralized_variable_hides or equal_formula or constant' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
