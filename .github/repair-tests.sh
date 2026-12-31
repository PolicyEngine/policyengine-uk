#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_claim_evidence.py policyengine_uk/tests/test_claims_all_entitled_benefits.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_housing_benefit_wtc_disregard_segments.py policyengine_uk/tests/test_legacy_award_work_properties.py policyengine_uk/tests/test_legacy_carer_premium_properties.py policyengine_uk/tests/test_legacy_miscellaneous_income.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_scottish_child_payment_changes_within_year.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py policyengine_uk/tests/test_tax_credits_income_pennies.py policyengine_uk/tests/test_tax_credits_rounding.py policyengine_uk/tests/test_tax_credits_withdrawal_rate.py policyengine_uk/tests/test_uc_legacy_closure_properties.py policyengine_uk/tests/test_uc_transitional_protection.py policyengine_uk/tests/test_working_tax_credit_exact_hours.py policyengine_uk/tests/test_wtc_partner_exception.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
