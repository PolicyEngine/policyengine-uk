#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_council_tax_exempt_dwellings.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_energy_bills_rebate_council_tax_reduction_properties.py policyengine_uk/tests/test_high_value_council_tax_surcharge_deferral.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_scottish_high_value_council_tax_thresholds.py policyengine_uk/tests/test_september_cpi_uprating_properties.py policyengine_uk/tests/test_water_uprating.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
