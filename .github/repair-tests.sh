#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_uc_childcare_charges.py policyengine_uk/tests/test_rent_of_sharers_boarders_and_lodgers_properties.py policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_lha_bedroom_young_people_properties.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_current_education_order.py policyengine_uk/tests/test_council_tax_reduction_hospital_applicant.py policyengine_uk/tests/test_childcare_birthday_terms.py policyengine_uk/tests/test_carer_support_payment.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_guard.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
