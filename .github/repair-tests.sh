#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap/housing_benefit_war_widows_pension.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/london_working_age_earnings_disregard.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_variable_code_sharing.py policyengine_uk/tests/test_variable_module_release.py policyengine_uk/tests/test_projection_horizon.py policyengine_uk/tests/test_missing_takeup_inputs.py policyengine_uk/tests/test_structural_reform_periods.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/test_stored_household_totals.py policyengine_uk/tests/test_entity_ids.py policyengine_uk/tests/test_dataframe_dataset.py policyengine_uk/tests/test_dataset_group_order.py policyengine_uk/tests/test_uprating_inputs_reach_data.py policyengine_uk/tests/test_measurement_branches.py policyengine_uk/tests/test_reform_representations.py policyengine_uk/tests/test_employment_income_tax_paid_projection.py policyengine_uk/tests/test_bsp_dataset_projection.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py policyengine_uk/tests/test_wtc_partner_exception.py policyengine_uk/tests/test_car_ved_reduction.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
