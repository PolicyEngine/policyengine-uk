#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_adopted_populations_export.py policyengine_uk/tests/test_adopted_populations_baseline.py policyengine_uk/tests/test_throwaway_all.py policyengine_uk/tests/test_throwaway_cost.py policyengine_uk/tests/test_household_subset.py -k 'not law-tax and not ni-ni and not ni-tax and not tax-ni' ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
