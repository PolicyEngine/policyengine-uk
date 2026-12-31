#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/housing_benefit_savings_credit_only.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/legacy_award_readers/mixed_age_couple_pension_credit_saving.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/legacy_award_readers/pension_credit_earnings_disregard.yaml policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits_pension_credit_passport.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_pension_credit.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
