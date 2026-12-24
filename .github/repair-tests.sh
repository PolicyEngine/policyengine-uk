#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/stamp_duty policyengine_uk/tests/policy/baseline/gov/revenue_scotland policyengine_uk/tests/policy/baseline/gov/wra policyengine_uk/tests/policy/baseline/gov/hmrc/isa policyengine_uk/tests/policy/baseline/consumption/main_home_purchase_inputs.yaml policyengine_uk/tests/policy/baseline/household/wealth/property_wealth_components.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/test_property_purchase_taxed_once.py policyengine_uk/tests/test_memberless_group_flags.py policyengine_uk/tests/test_property_wealth_components.py policyengine_uk/tests/test_residential_property_uprating.py policyengine_uk/tests/test_data_source_provenance.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_trading_allowance_claim_status_data_year.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/test_property_transaction_tax_purchase_properties.py policyengine_uk/tests/test_main_residence_expected_sdlt_properties.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_state_pension_dataset_years.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
