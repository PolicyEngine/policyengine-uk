#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_benefit_cap_northern_ireland_start_properties.py policyengine_uk/tests/test_child_benefit_charge_parents_only.py policyengine_uk/tests/test_child_benefit_opt_out.py policyengine_uk/tests/test_director_ni_crossed_limits.py policyengine_uk/tests/test_employer_ni_age_within_year.py policyengine_uk/tests/test_household_child_benefit_charge_families.py policyengine_uk/tests/test_ni_class_2_weeks.py policyengine_uk/tests/test_ni_class_4_sixteenth_birthday.py policyengine_uk/tests/test_ni_full_year_director_2022.py policyengine_uk/tests/test_ni_parameter_scales.py policyengine_uk/tests/test_ni_scale_equivalence.py policyengine_uk/tests/test_ni_threshold_freeze.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
