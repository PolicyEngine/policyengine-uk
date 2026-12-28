#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_award_boundaries.py policyengine_uk/tests/test_disability_awards_open_other_rules.py policyengine_uk/tests/test_income_support_benefits_counted.py policyengine_uk/tests/test_income_support_premiums_and_spells.py policyengine_uk/tests/test_social_under_occupancy.py policyengine_uk/tests/test_uc_childcare_charges.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
