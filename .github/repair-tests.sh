#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_cared_for_person.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_earnings_limit.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_earnings_limit_projection.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_education.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_ni_care.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_overlapping_benefits.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_pension_contribution_deduction_rate.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_weekly_profit.yaml policyengine_uk/tests/policy/reforms/oct_2026_budget/carers_allowance_earnings_taper.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
