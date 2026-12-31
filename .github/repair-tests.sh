#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_award_boundaries.py policyengine_uk/tests/test_hb_esa_claims.py policyengine_uk/tests/test_hb_uc_assessment.py policyengine_uk/tests/test_hb_under_65_category_dates.py policyengine_uk/tests/test_social_under_occupancy.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
