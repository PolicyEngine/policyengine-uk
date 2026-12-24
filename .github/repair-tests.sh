#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/scottish_ctr_before_april_2022.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/working_age_lcw_and_supplied_uc.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/scottish_bands_e_to_h.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
