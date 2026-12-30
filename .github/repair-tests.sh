#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_single_precision.py policyengine_uk/tests/test_state_pension_deferral.py policyengine_uk/tests/test_state_pension_legal_split.py policyengine_uk/tests/test_income_tax_allocation.py policyengine_uk/tests/test_income_tax_allocation_recalculates.py policyengine_uk/tests/test_single_precision.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
