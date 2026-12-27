#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_benefit_cap_northern_ireland_start_properties.py policyengine_uk/tests/test_claimant_not_own_child_properties.py policyengine_uk/tests/test_cost_of_living_payment_february_2023_award.py policyengine_uk/tests/test_ctc_family_element.py policyengine_uk/tests/test_esa_income_pension_age_properties.py policyengine_uk/tests/test_housing_benefit_segment_masks.py policyengine_uk/tests/test_removed_parameter.py policyengine_uk/tests/test_tax_credit_boundaries.py policyengine_uk/tests/test_tax_credits_pension_credit_passport_properties.py policyengine_uk/tests/test_tax_credits_previous_year_income.py policyengine_uk/tests/test_tax_credits_rounding.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_working_tax_credit_eligibility_properties.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py policyengine_uk/tests/test_wtc_partner_exception.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
