#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/national_insurance policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income/income_floor -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_join_hand.py policyengine_uk/tests/test_ni_class_1_age_properties.py policyengine_uk/tests/test_ni_class_2.py policyengine_uk/tests/test_ni_class_2_weeks.py policyengine_uk/tests/test_ni_class_4_maximum.py policyengine_uk/tests/test_ni_class_4_properties.py policyengine_uk/tests/test_ni_class_4_statute.py policyengine_uk/tests/test_uc_minimum_income_floor_properties.py policyengine_uk/tests/test_employee_ni_age_within_year.py policyengine_uk/tests/test_ni_scale_equivalence.py policyengine_uk/tests/test_ni_class_4_sixteenth_birthday.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
