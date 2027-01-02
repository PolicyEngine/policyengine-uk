#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/state_pension_report_year.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader.py policyengine_uk/tests/test_pension_report_year.py policyengine_uk/tests/test_pension_report_cohort.py policyengine_uk/tests/test_pension_boundary_inputs.py policyengine_uk/tests/test_pension_observations.py policyengine_uk/tests/test_reported_pension_projection.py policyengine_uk/tests/test_state_pension_legal_split.py policyengine_uk/tests/test_state_pension_no_split.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_state_pension_components.py policyengine_uk/tests/test_state_pension_subset.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
