#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_capital_valuation_properties.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_dated_reform_routes.py policyengine_uk/tests/test_employee_ni_age_within_year.py policyengine_uk/tests/test_lha_published_rates.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_trading_loss_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
