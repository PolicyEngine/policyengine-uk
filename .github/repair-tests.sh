#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carried_interest_losses.py policyengine_uk/tests/test_carried_interest_trading_income.py policyengine_uk/tests/test_capital_gains_responses.py policyengine_uk/tests/test_capital_gains_response_default.py policyengine_uk/tests/test_capital_gains_tax_components.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
