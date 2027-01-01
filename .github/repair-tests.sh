#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_director_birthday.py policyengine_uk/tests/test_ni_class_2_weeks.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_carer_overlapping_benefits_properties.py policyengine_uk/tests/test_esa_income_pension_age_properties.py policyengine_uk/tests/test_ni_metadata_compat.py policyengine_uk/tests/test_uc_earnings_thresholds.py policyengine_uk/tests/test_director_ni_reforms.py policyengine_uk/tests/test_ni_class_2.py policyengine_uk/tests/test_scottish_carer_supplement_award_weeks_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
