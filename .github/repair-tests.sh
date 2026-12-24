#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/test_property_transaction_tax_purchase_properties.py policyengine_uk/tests/test_main_residence_expected_sdlt_properties.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_state_pension_dataset_years.py policyengine_uk/tests/test_sdlt_counted_once_properties.py policyengine_uk/tests/test_population_shares.py policyengine_uk/tests/test_stored_draw_input_source.py policyengine_uk/tests/test_property_purchase_taxed_once.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
