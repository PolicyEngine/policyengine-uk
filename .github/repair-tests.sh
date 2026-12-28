#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/state_pension policyengine_uk/tests/policy/baseline/gov/dwp/basic_state_pension.yaml policyengine_uk/tests/policy/baseline/gov/dwp/new_state_pension.yaml policyengine_uk/tests/policy/baseline/gov/dwp/state_pension_age_addition.yaml policyengine_uk/tests/policy/baseline/gov/dwp/state_pension_type.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_overlapping_benefits.yaml policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits_state_pension_step_one.yaml policyengine_uk/tests/policy/baseline/gov/dwp/winter_fuel_allowance.yaml policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit_pension_age_means_test.yaml policyengine_uk/tests/policy/baseline/gov/gov_spending.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income/uc_state_pension.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_rules.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
