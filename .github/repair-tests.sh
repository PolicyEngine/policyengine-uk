#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/child_tax_credit_school_leaver_routes.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/non_dep_deduction/non_dependant_deduction_review_cases.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/universal_credit/uc_receives_attendance_allowance.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit/guarantee_credit/severe_disability_hospital_deeming.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/gambling_duty/integration.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/london_working_age_childcare_charges.yaml policyengine_uk/tests/policy/integration/uc_disabled_child_addition.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_excise_schedules.py policyengine_uk/tests/test_listing_order.py policyengine_uk/tests/test_severe_disability_afcs_properties.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
