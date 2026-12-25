#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pip_points.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_z1.py policyengine_uk/tests/test_afip_with_pip_or_dla.py policyengine_uk/tests/test_severe_disability_afcs_properties.py policyengine_uk/tests/test_carer_and_dla_minimum_ages.py policyengine_uk/tests/test_enhanced_disability_premium_properties.py policyengine_uk/tests/test_severe_disability_premium_properties.py policyengine_uk/tests/test_severe_disability_addition_properties.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py policyengine_uk/tests/test_pip_points_mixed_people.py policyengine_uk/tests/test_cares_for_severely_disabled_person_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
