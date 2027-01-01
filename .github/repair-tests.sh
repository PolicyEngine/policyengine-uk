#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_contracted_out_rounding.py policyengine_uk/tests/test_director_birthday.py policyengine_uk/tests/test_employee_ni_age_within_year.py policyengine_uk/tests/test_employer_ni_zero_rate_consumers.py policyengine_uk/tests/test_ni_class_2.py policyengine_uk/tests/test_ni_class_4_profits_properties.py policyengine_uk/tests/test_ni_class_4_statute.py policyengine_uk/tests/test_ni_full_year_director_2022.py policyengine_uk/tests/test_ni_metadata_compat.py policyengine_uk/tests/test_ni_pip_loss.py policyengine_uk/tests/test_ni_secondary_threshold.py policyengine_uk/tests/test_ni_threshold_freeze.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_recalculation_counts.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
