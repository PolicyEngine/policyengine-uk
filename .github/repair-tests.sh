#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_overlap_weeks.py policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_esa_income_non_dependants_simulation.py policyengine_uk/tests/test_jsa_income_descriptions.py policyengine_uk/tests/test_scottish_ctr_boundaries.py policyengine_uk/tests/test_weekly_overlaps.py policyengine_uk/tests/test_carers_allowance_care_charges.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_jsa_assessed_weeks_across_years.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_disable_simulated_benefits_esa_holder.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_scottish_child_payment_baby_bonus.py policyengine_uk/tests/test_sda_overlapping_benefits.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
