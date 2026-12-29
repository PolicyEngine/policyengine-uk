#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_council_tax_disabled_band_reduction.py policyengine_uk/tests/test_exact_amounts.py policyengine_uk/tests/test_high_value_council_tax_surcharge_additional_home.py policyengine_uk/tests/test_high_value_council_tax_surcharge_liability.py policyengine_uk/tests/test_lbtt_first_buyers_relief_is_optional.py policyengine_uk/tests/test_main_residence_land_value.py policyengine_uk/tests/test_property_transaction_tax_purchase_properties.py policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/test_sdlt_pre_2014_properties.py policyengine_uk/tests/test_uc_property_capital.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
