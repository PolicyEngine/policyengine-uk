#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe/childcare_grant policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/applicable_income policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_wales_childcare_tax_credits.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_housing_benefit_childcare_properties.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_childcare_grant.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_tax_credits_previous_year_income.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py policyengine_uk/tests/test_listing_order.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
