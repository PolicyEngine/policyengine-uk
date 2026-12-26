#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/social_security_scotland policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit policyengine_uk/tests/policy/baseline/finance/benefit/family/income_support policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/income policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_tax_deduction.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_carer_support_payment.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_pensioner_earnings_disregard.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_devolved_working_age.yaml policyengine_uk/tests/policy/integration -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carers_allowance_supplement.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
