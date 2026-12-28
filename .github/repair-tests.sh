#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/zz_settle.yaml policyengine_uk/tests/policy/baseline/consumption policyengine_uk/tests/policy/baseline/household policyengine_uk/tests/policy/baseline/demographic policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests policyengine_uk/tests/policy/baseline/gov/dwp/means_test_income_members.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/hmrc/child_benefit policyengine_uk/tests/policy/baseline/gov/social_security_scotland policyengine_uk/tests/policy/baseline/gov/treasury policyengine_uk/tests/policy/baseline/finance/benefit/carer_premium.yaml policyengine_uk/tests/policy/baseline/finance/benefit/means_tests_young_person_income.yaml policyengine_uk/tests/policy/integration -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
