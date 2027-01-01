#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carers_allowance_mixed_earnings_precision.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_employee_ni_age_within_year.py policyengine_uk/tests/test_disable_simulated_benefits_esa_holder.py policyengine_uk/tests/test_ni_class_4_maximum.py policyengine_uk/tests/test_scottish_limits_before_2017.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_income_support_earnings_disregard_properties.py policyengine_uk/tests/test_pension_credit_carer_addition_rates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
