#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_support_payment_education_couples.py policyengine_uk/tests/test_esa_income_abolition_properties.py policyengine_uk/tests/test_jsa_and_meals_amounts_after_2026.py policyengine_uk/tests/test_scottish_child_payment_changes_within_year.py policyengine_uk/tests/test_tax_band_scottish_properties.py policyengine_uk/tests/test_carer_overlapping_benefits_properties.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_scottish_welsh_ctr_income.py policyengine_uk/tests/test_carer_and_dla_minimum_ages.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_scottish_benefit_uprating.py policyengine_uk/tests/test_scottish_top_rate.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
