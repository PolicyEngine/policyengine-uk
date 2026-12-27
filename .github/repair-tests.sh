#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_benefit_lists.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_crossed_national_insurance_thresholds.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_joint_rent_measured_limits.py policyengine_uk/tests/test_land_transaction_tax_before_2018.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
