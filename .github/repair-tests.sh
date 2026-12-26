#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/tax/income_tax/savings_starter_rate_income.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/allowances/marriage_allowance.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/pensions/pension_contributions_relief.yaml policyengine_uk/tests/policy/reforms/oct_2026_budget/savings_property_income_rates.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zz_reader_m5.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_marriage_allowance_boundary_cases.py policyengine_uk/tests/test_budget_2026_savings_property_rates_properties.py policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_pension_annual_allowance_properties.py policyengine_uk/tests/test_savings_starting_rate_indexation.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
