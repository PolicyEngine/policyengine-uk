#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_zy_reader_two.py policyengine_uk/tests/test_sda_overlapping_benefits.py policyengine_uk/tests/test_wtc_partner_exception.py policyengine_uk/tests/test_state_pension_components.py policyengine_uk/tests/test_council_tax_reduction_prescribed_benefits_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
