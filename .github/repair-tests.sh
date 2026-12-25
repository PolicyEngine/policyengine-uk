#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/historical_2015_parameters.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/allowances policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/bases policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/charges policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/dividend_income_tax.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/dividend_band_dates.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_income_tax_2015_parameters.py policyengine_uk/tests/test_dividend_band_dates.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_income_tax_allocation_recalculates.py policyengine_uk/tests/test_marriage_allowance_least_liability_properties.py policyengine_uk/tests/test_child_benefit_charge_rounding_properties.py policyengine_uk/tests/test_adjusted_net_income_pension_relief.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
