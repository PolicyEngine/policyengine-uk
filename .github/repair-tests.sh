#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_armed_forces_operations_exemption_dates.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_housing_benefit_lha_bedroom_dates.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_tax_band_scottish_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
