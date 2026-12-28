#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_annual_allowance_2015_16.py policyengine_uk/tests/test_scottish_income_tax_rates.py policyengine_uk/tests/test_savings_starting_rate_indexation.py policyengine_uk/tests/test_welsh_income_tax_branches.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
