#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_share_gifts_net_income.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_pension_annual_allowance_taper.py policyengine_uk/tests/test_pension_annual_allowance_properties.py policyengine_uk/tests/test_money_purchase_annual_allowance.py policyengine_uk/tests/test_finance_cost_limit_net_pay.py policyengine_uk/tests/test_child_benefit_opt_out.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
