#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit/pension_credit_carer_income.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit/pension_credit_war_pension_income.yaml policyengine_uk/tests/policy/baseline/gov/dwp/widowed_parents_allowance.yaml policyengine_uk/tests/policy/baseline/household/income/household_benefits.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_northern_ireland_benefit_cap_payment_properties.py policyengine_uk/tests/test_northern_ireland_energy_payment_properties.py policyengine_uk/tests/test_fiscal_partition.py policyengine_uk/tests/test_child_maintenance_service_rates.py policyengine_uk/tests/test_household_benefits_properties.py policyengine_uk/tests/test_gov_spending_properties.py policyengine_uk/tests/test_supplied_input_tightening.py policyengine_uk/tests/test_input_records.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_unused_annual_allowance_projection.py policyengine_uk/tests/test_household_income_decile.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
