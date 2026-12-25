#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe policyengine_uk/tests/policy/baseline/household/demographic/resolved_household_head.yaml policyengine_uk/tests/code_health -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_student_support_child_net_income.py policyengine_uk/tests/test_grants_for_dependants_income.py policyengine_uk/tests/test_dfe_childcare_student_support_properties.py policyengine_uk/tests/test_household_head_agreement_properties.py policyengine_uk/tests/test_maintenance_loan_proxies.py policyengine_uk/tests/test_child_and_adult_definitions_properties.py policyengine_uk/tests/test_wales_childcare_offer_income_sources.py policyengine_uk/tests/test_supplied_inputs.py policyengine_uk/tests/test_missing_takeup_inputs.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
