#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_energy_bills_rebate_northern_ireland_properties.py policyengine_uk/tests/test_energy_price_indices.py policyengine_uk/tests/test_household_energy_payment_income_measures.py policyengine_uk/tests/test_northern_ireland_energy_payment_properties.py policyengine_uk/tests/test_scottish_carer_supplement_award_weeks_properties.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_scottish_high_value_council_tax_thresholds.py policyengine_uk/tests/test_scottish_student_ctr.py policyengine_uk/tests/test_scottish_welsh_ctr_income.py policyengine_uk/tests/test_input_carry_over.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
