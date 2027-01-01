#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_entered_support_weeks.py policyengine_uk/tests/test_carer_overlapping_benefits_properties.py policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_benefit_lists.py policyengine_uk/tests/test_jsa_and_meals_amounts_after_2026.py policyengine_uk/tests/test_pension_credit_carer_addition_rates.py policyengine_uk/tests/test_scottish_child_payment_baby_bonus.py policyengine_uk/tests/test_scottish_income_tax_rates.py policyengine_uk/tests/test_scottish_welsh_ctr_income.py policyengine_uk/tests/test_weekly_overlaps.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
