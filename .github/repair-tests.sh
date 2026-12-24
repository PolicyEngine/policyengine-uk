#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/non_dep_deduction/housing_benefit_non_dep_gross_income.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/charges/winter_fuel_payment_charge.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_non_dep_gross_income.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_isa_accounting.py policyengine_uk/tests/test_savings_income_uprating.py policyengine_uk/tests/test_growth_index_first_year.py policyengine_uk/tests/test_projection_horizon.py policyengine_uk/tests/test_entity_contract.py policyengine_uk/tests/test_income_concepts_properties.py policyengine_uk/tests/test_input_dataframe_data_year.py policyengine_uk/tests/test_subsample.py policyengine_uk/tests/test_in_place_uprating_enum_tables.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_economic_assumption_horizon.py policyengine_uk/tests/test_uprating_inputs_reach_data.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
