#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_earnings_limit.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/carer_support_payment_earnings_limit.yaml policyengine_uk/tests/policy/integration/carer_support_payment_age_and_earnings.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/national_insurance/class_1/ni_class_1_full_year_director_2022.yaml policyengine_uk/tests/policy/baseline/gov/dwp/carers_allowance_pension_contribution_deduction_rate.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carers_class_1_pennies.py policyengine_uk/tests/test_carers_allowance_care_charges.py policyengine_uk/tests/test_carers_allowance_earnings_limit_properties.py policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_carers_allowance_earnings_taper.py policyengine_uk/tests/test_carers_allowance_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_young_carer_grant.py policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_ni_full_year_director_2022.py policyengine_uk/tests/test_employee_ni_age_within_year.py policyengine_uk/tests/test_exact_limits_hold.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
