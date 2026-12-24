#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_zz_work_diff.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_marriage_allowance_properties.py policyengine_uk/tests/test_structural_reform_periods.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
