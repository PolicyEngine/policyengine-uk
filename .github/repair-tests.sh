#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_maternity_allowance_properties.py policyengine_uk/tests/test_carer_support_payment_education_couples.py policyengine_uk/tests/test_carers_allowance_mixed_earnings_precision.py policyengine_uk/tests/test_ctr_working_age_hospital_severe.py policyengine_uk/tests/test_jsa_income_descriptions.py policyengine_uk/tests/test_removed_carer_premium_parameter.py policyengine_uk/tests/test_scottish_council_tax_no_resident_discount.py policyengine_uk/tests/test_scottish_student_ctr.py policyengine_uk/tests/test_tax_band_scottish_properties.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
