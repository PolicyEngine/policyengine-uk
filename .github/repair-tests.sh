#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/pension_age_earnings_uprating.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/council_tax/high_value_council_tax_surcharge.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/council_tax/high_value_council_tax_surcharge_additional_home.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/council_tax/high_value_council_tax_surcharge_deferral.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/september_cpi_uprating.yaml policyengine_uk/tests/policy/reforms/scottish_high_value_council_tax/high_value_council_tax.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
