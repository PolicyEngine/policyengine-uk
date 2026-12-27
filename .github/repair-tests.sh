#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap.yaml policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap_by_scheme.yaml policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit_on_passporting_benefit.yaml policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit_pension_age_means_test.yaml policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests policyengine_uk/tests/policy/baseline/gov/local_authorities policyengine_uk/tests/policy/baseline/gov/dfe policyengine_uk/tests/policy/reforms/parametric/basic_income/basic_income.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
