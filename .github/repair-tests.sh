#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_class_4_match_in_a_pay_step.py policyengine_uk/tests/test_director_ni_crossed_limits.py policyengine_uk/tests/test_employer_ni_age_within_year.py policyengine_uk/tests/test_employer_ni_zero_rates.py policyengine_uk/tests/test_ni_class_2_weeks.py policyengine_uk/tests/test_ni_class_4_properties.py policyengine_uk/tests/test_ni_coinciding_thresholds.py policyengine_uk/tests/test_ni_full_year_director_years.py policyengine_uk/tests/test_ni_parameter_scales.py policyengine_uk/tests/test_ni_rent_claims.py policyengine_uk/tests/test_ni_shared_social_rent.py policyengine_uk/tests/test_salary_sacrifice_ni_measure_properties.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
