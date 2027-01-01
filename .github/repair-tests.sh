#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_carers_allowance_earnings_limit_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_hb_under_65_category_dates.py policyengine_uk/tests/test_income_support_benefits_counted.py policyengine_uk/tests/test_income_support_premiums_and_spells.py policyengine_uk/tests/test_means_test_income_properties.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_pension_credit_housing_deductions.py policyengine_uk/tests/test_pension_credit_statutory_pay_properties.py policyengine_uk/tests/test_pension_credit_young_person_income_support.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_uc_responsible_carer_order.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
