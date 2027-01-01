#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_unit_non_dependant_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_hospital_carer_order.py policyengine_uk/tests/test_housing_benefit_lha_order_properties.py policyengine_uk/tests/test_lha_bedroom_young_people_properties.py policyengine_uk/tests/test_lha_published_rates.py policyengine_uk/tests/test_non_dependant_cycle_contracts.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_severe_disability_hospital_patient.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
