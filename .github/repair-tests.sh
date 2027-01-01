#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_abolish_benefit_cap_scenario.py policyengine_uk/tests/test_disable_simulated_benefits_benefit_cap.py policyengine_uk/tests/test_student_couples.py policyengine_uk/tests/test_uc_award_length.py policyengine_uk/tests/test_uc_health_element_after_freeze.py policyengine_uk/tests/test_uc_qualifying_young_person_legacy_closure.py policyengine_uk/tests/test_uc_unearned_miscellaneous_income_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
