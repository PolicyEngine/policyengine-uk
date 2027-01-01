#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_uc_afip_housing_contribution_properties.py policyengine_uk/tests/test_uc_property_capital_mock.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_foster_childcare_grant.py policyengine_uk/tests/test_student_income_properties.py policyengine_uk/tests/test_uc_health_draw.py policyengine_uk/tests/test_uc_work_allowances_before_april_2016.py policyengine_uk/tests/test_council_tax_reduction_pensioner_earnings_disregard_properties.py policyengine_uk/tests/test_scottish_child_payment_changes_within_year.py policyengine_uk/tests/test_uc_childcare_dates.py policyengine_uk/tests/test_uc_qualifying_young_person_legacy_closure.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
