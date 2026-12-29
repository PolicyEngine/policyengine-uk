#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/consumption/rent/householder_rent_facts.yaml policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests/miscellaneous_income.yaml policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests/voluntary_national_insurance.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_carer_support_payment.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_tax_deduction.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/london_working_age_earnings_disregard.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/part_2_capital_income.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/oxford/council_tax_reduction/oxford_council_tax_reduction_universal_credit_earlier_years.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_basic_income_means_tests.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_council_tax_reduction_prescribed_benefits_properties.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_london_ctr_earnings_disregard.py policyengine_uk/tests/test_pension_credit_war_pension_properties.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_gift_aid_means_tests.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
