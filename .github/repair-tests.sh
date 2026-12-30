#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_employer_ni_age_within_year.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_income_support_eligibility_properties.py policyengine_uk/tests/test_jsa_income_descriptions.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_ni_class_4_maximum.py policyengine_uk/tests/test_ni_full_year_director_2022.py policyengine_uk/tests/test_ni_scale_equivalence.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/test_uc_work_allowances_before_april_2016.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
