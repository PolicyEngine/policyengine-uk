#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_scottish_student_ctr.py policyengine_uk/tests/test_uc_claimant_income_properties.py policyengine_uk/tests/test_uc_health_warnings.py policyengine_uk/tests/test_uc_receiving_education_properties.py policyengine_uk/tests/test_winter_fuel_payment_charge_ceiling_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
