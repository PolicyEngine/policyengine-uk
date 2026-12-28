#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_council_tax_reduction_entered_charges.py policyengine_uk/tests/test_council_tax_reduction_miscellaneous_relief_integration.py policyengine_uk/tests/test_council_tax_reduction_tax_ceiling.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_council_tax_reduction_tax_relief_branches.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_carers_allowance_supplement.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
