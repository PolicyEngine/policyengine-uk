#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_capital_gains_projection.py policyengine_uk/tests/test_council_tax_discount_disregards.py policyengine_uk/tests/test_council_tax_reduction_maintenance_wpa.py policyengine_uk/tests/test_council_tax_reduction_shared_home_deductions.py policyengine_uk/tests/test_employment_income_tax_paid_projection.py policyengine_uk/tests/test_high_value_council_tax_surcharge_additional_home.py policyengine_uk/tests/test_pension_credit_guarantee_reform_projections.py policyengine_uk/tests/test_savings_credit_threshold_projection.py policyengine_uk/tests/test_scottish_ctr_looked_after_children.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_water_bills_growth.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
