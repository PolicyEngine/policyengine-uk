#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_means_test_income_properties.py policyengine_uk/tests/test_esa_income_means_test.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_employment_income_tax_paid.py policyengine_uk/tests/test_legacy_miscellaneous_income.py policyengine_uk/tests/test_listing_order.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
