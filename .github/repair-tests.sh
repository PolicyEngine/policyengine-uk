#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_income_support_pensioner_premium.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_later_inputs_reach_grown_years.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_tax_credits_previous_year_income.py policyengine_uk/tests/test_uc_qualifying_young_person_existing_benefits_properties.py policyengine_uk/tests/test_working_tax_credit_exact_hours.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
