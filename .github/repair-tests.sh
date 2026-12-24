#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_cps_marriage_allowance_readers.py policyengine_uk/tests/test_cps_supplied_marriage_allowance.py policyengine_uk/tests/test_income_concepts_properties.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_ni_class_2.py policyengine_uk/tests/test_pension_credit_income_losses.py policyengine_uk/tests/test_statutory_pension_edges.py policyengine_uk/tests/test_trading_allowance_claim_status_properties.py policyengine_uk/tests/test_trading_allowance_miscellaneous_income_properties.py policyengine_uk/tests/test_trading_allowance_properties.py policyengine_uk/tests/test_salary_sacrifice_ni_only.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
