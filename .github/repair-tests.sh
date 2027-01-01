#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_half_penny.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_housing_benefit_reported_capital_properties.py policyengine_uk/tests/test_income_tax_allocation_recalculates.py policyengine_uk/tests/test_marriage_allowance_rounding_increment.py policyengine_uk/tests/test_uc_income_tax_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
