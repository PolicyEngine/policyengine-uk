#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_child_disability_payment_exemption.py policyengine_uk/tests/test_childcare_costs_of_much_younger_partner.py policyengine_uk/tests/test_childcare_grant.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_benefit_lists.py policyengine_uk/tests/test_ctc_family_element.py policyengine_uk/tests/test_extended_childcare_term_share.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_london_childcare.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_severe_disability_hospital_patient.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_uc_childcare_dates.py policyengine_uk/tests/test_unrelated_household_disability_benefits.py policyengine_uk/tests/test_working_tax_credit_exact_hours.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
