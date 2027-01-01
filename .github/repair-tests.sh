#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_hbai_property_income_properties.py policyengine_uk/tests/test_lifetime_isa_capital.py policyengine_uk/tests/test_property_income_band_base_properties.py policyengine_uk/tests/test_property_wealth_components.py policyengine_uk/tests/test_uc_property_capital.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
