#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc policyengine_uk/tests/policy/baseline/contrib policyengine_uk/tests/policy/baseline/gov/dwp/capital_valuation.yaml policyengine_uk/tests/policy/baseline/gov/dwp/capital_valuation_share_split.yaml policyengine_uk/tests/policy/baseline/gov/dwp/cash_isa_capital.yaml policyengine_uk/tests/policy/baseline/gov/dwp/lifetime_isa_capital.yaml policyengine_uk/tests/policy/baseline/gov/dwp/person_isa_capital.yaml policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit_pension_age_means_test.yaml policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
