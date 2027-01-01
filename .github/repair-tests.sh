#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pension_report_year.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_pension_credit_late_inputs.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_state_pension_split_properties.py policyengine_uk/tests/test_uc_qualifying_young_person_neutralised_benefits.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
