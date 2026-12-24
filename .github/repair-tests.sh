#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_tax_ceiling.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_council_tax_reduction_miscellaneous_relief_integration.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_council_tax_reduction_tax_relief_branches.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_london_ctr_earnings_disregard.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_trading_loss_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
