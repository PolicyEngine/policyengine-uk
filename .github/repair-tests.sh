#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_september_review.py policyengine_uk/tests/test_childcare_critical_worker_income_limit.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_housing_benefit_childcare_properties.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_uc_coronavirus_uplift.py policyengine_uk/tests/test_uc_employment_expenses.py policyengine_uk/tests/test_uc_incapacity_income.py policyengine_uk/tests/test_uc_non_dep_deduction_dates.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_uc_statutory_pay_properties.py policyengine_uk/tests/test_wales_childcare_offer_exact_limit.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
