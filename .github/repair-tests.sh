#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_scottish_stored_bills.py policyengine_uk/tests/test_council_tax_disabled_band_reduction.py policyengine_uk/tests/test_council_tax_reduction_claimant_family_scheme_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_council_tax_uprating.py policyengine_uk/tests/test_high_value_council_tax_surcharge_deferral.py policyengine_uk/tests/test_oxford_council_tax_reduction_band_limits.py policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/test_september_cpi_uprating.py policyengine_uk/tests/test_household_subset.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
