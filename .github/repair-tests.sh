#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader.py policyengine_uk/tests/test_hb_component_pay.py policyengine_uk/tests/test_hb_assessed_spare_room.py policyengine_uk/tests/test_hb_decision_and_spare_bedroom.py policyengine_uk/tests/test_hb_decision_families.py policyengine_uk/tests/test_hb_enhanced_premium.py policyengine_uk/tests/test_hb_uc_assessment.py policyengine_uk/tests/test_housing_benefit_credited_couples.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
