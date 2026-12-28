#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_claimant_family_scheme_properties.py policyengine_uk/tests/test_council_tax_reduction_half_penny.py policyengine_uk/tests/test_scottish_ctr_boundaries.py policyengine_uk/tests/test_contributory_esa_assessed_award.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
