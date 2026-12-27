#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/pensions policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax policyengine_uk/tests/policy/baseline/gov/hmrc/child_benefit -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_gift_boundaries.py policyengine_uk/tests/test_share_gifts_net_income.py policyengine_uk/tests/test_cps_marriage_tax_reforms.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_pension_annual_allowance_taper.py policyengine_uk/tests/test_pension_annual_allowance_properties.py policyengine_uk/tests/test_statutory_pension_edges.py policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_higher_earner_order.py policyengine_uk/tests/test_child_benefit_charge_rounding_properties.py policyengine_uk/tests/test_annual_allowance_2015_16.py policyengine_uk/tests/test_money_purchase_annual_allowance.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
