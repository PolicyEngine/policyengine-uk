#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_young_carer_grant_shared.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_carer_and_dla_minimum_ages.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_hospital_carer_order.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_scottish_carer_supplement_award_weeks_properties.py policyengine_uk/tests/test_scottish_child_payment_changes_within_year.py policyengine_uk/tests/test_scottish_ctr_boundaries.py policyengine_uk/tests/test_scottish_income_tax_rates.py policyengine_uk/tests/test_scottish_student_ctr.py policyengine_uk/tests/test_scottish_uc_childcare_cap_dates.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_young_carer_grant_dates.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
