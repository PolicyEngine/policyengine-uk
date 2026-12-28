#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_lha_scheme_split_properties.py policyengine_uk/tests/test_claimant_rent.py policyengine_uk/tests/test_excise_schedules.py policyengine_uk/tests/test_housing_benefit_income_related_benefit_passport_properties.py policyengine_uk/tests/test_housing_benefit_unused_bedrooms.py policyengine_uk/tests/test_lha_mobile_homes_properties.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_tax_credit_boundaries.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
