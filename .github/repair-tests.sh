#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/test_state_pension_dataset_years.py policyengine_uk/tests/test_statutory_pension_edges.py policyengine_uk/tests/test_uc_qualifying_young_person_neutralised_benefits.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_entered_directly_lifecycle.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py policyengine_uk/tests/test_pension_tax_allowance_supplied_total.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
