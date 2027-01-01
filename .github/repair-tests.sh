#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_scottish_stored_bills.py policyengine_uk/tests/test_council_tax_exempt_dwellings.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_english_council_tax_joint_liability.py policyengine_uk/tests/test_no_economic_assumptions.py policyengine_uk/tests/test_scottish_benefit_uprating.py policyengine_uk/tests/test_year_specific_inputs_uprating.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
