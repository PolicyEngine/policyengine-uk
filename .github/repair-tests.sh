#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_young_carer_grant_order.py policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_carers_allowance_class_1_precision.py policyengine_uk/tests/test_carers_allowance_mixed_earnings_precision.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_date_of_birth.py policyengine_uk/tests/test_hb_under_65_category_dates.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_ni_class_4_sixteenth_birthday.py policyengine_uk/tests/test_removed_carer_premium_parameter.py policyengine_uk/tests/test_scottish_child_payment_baby_bonus.py policyengine_uk/tests/test_scottish_ctr_boundaries.py policyengine_uk/tests/test_scottish_limits_before_2017.py policyengine_uk/tests/test_scottish_top_rate.py policyengine_uk/tests/test_stored_birthday_projection.py policyengine_uk/tests/test_tax_credit_births.py policyengine_uk/tests/test_uc_non_dep_deduction_dates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
