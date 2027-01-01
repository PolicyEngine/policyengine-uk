#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_household_subset_current_law.py policyengine_uk/tests/test_oxford_council_tax_reduction_band_limits.py policyengine_uk/tests/test_contracted_out_ni.py policyengine_uk/tests/test_director_ni_crossed_limits.py policyengine_uk/tests/test_ni_class_1_age_properties.py policyengine_uk/tests/test_salary_sacrifice_ni_only.py policyengine_uk/tests/test_carers_allowance_earnings_taper.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_ni_threshold_freeze.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
