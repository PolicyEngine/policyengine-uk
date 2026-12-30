#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_employee_ni_age_within_year.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_income_support_earnings_disregard_properties.py policyengine_uk/tests/test_jsa_contrib_rate_labels.py policyengine_uk/tests/test_legacy_closure_scope.py policyengine_uk/tests/test_ni_class_2_weeks.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_ni_pip_loss.py policyengine_uk/tests/test_pension_credit_young_person_income_support.py policyengine_uk/tests/test_uc_qualifying_young_person_legacy_closure.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
