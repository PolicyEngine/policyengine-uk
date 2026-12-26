#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_e.py policyengine_uk/tests/test_childcare_birthday_receiving.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_childcare_entitlement_floor_properties.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_extended_childcare_term_share.py policyengine_uk/tests/test_working_parent_hours_by_term.py policyengine_uk/tests/test_working_parent_hours_leave.py policyengine_uk/tests/test_two_year_old_places_exact_limit.py policyengine_uk/tests/test_targeted_childcare_guarantee_credit_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
