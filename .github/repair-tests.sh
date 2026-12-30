#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_empty_family_pays_nothing.py policyengine_uk/tests/test_memberless_group_flags.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_withheld_reasons.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_latest_data_smoke.py policyengine_uk/tests/test_memberless_group_flags.py policyengine_uk/tests/test_reform_representations.py policyengine_uk/tests/test_subsample.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
