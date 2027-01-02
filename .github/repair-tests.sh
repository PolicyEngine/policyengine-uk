#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_afip_uprating.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_road_fuel_volume_uprating.py policyengine_uk/tests/test_scottish_ctr_looked_after_children.py policyengine_uk/tests/test_september_cpi_uprating_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
