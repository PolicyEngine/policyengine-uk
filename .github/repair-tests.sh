#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_children_tariff_properties.py policyengine_uk/tests/test_council_tax_reduction_wales_childcare_tax_credits.py policyengine_uk/tests/test_english_council_tax_joint_liability.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_projected_band_d.py policyengine_uk/tests/test_scottish_carer_supplement_award_weeks_properties.py policyengine_uk/tests/test_scottish_limits_before_2017.py policyengine_uk/tests/test_student_loan_balance_uprating.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
