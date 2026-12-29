#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_current_education_order.py policyengine_uk/tests/test_entered_couple_age_gap.py policyengine_uk/tests/test_household_input_comparisons.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_parental_pay_carry.py policyengine_uk/tests/test_social_under_occupancy.py policyengine_uk/tests/test_unrelated_household_disability_benefits.py policyengine_uk/tests/test_unrelated_household_formulas.py policyengine_uk/tests/test_unrelated_household_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
