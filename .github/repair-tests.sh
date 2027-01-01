#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_afip_uprating.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_entered_directly_lifecycle.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py policyengine_uk/tests/test_pension_index_ends_on_its_own_year.py policyengine_uk/tests/test_rail_usage_uprating.py policyengine_uk/tests/test_state_pension_age.py policyengine_uk/tests/test_state_pension_split_properties.py policyengine_uk/tests/test_tax_credit_entered_elements.py policyengine_uk/tests/test_war_disablement_pension_basic_rates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
