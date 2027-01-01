#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_bus_fare_parameters.py policyengine_uk/tests/test_fiscal_year_parameters.py policyengine_uk/tests/test_lbtt_additional_dwelling_supplement_start.py policyengine_uk/tests/test_lease_review_guidance.py policyengine_uk/tests/test_main_residence_expected_sdlt_properties.py policyengine_uk/tests/test_sdlt_counted_once_properties.py policyengine_uk/tests/test_sdlt_pre_2014_properties.py policyengine_uk/tests/test_welsh_residential_ltt_rates.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
