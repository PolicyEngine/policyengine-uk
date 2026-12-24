#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/household/income/hbai_income_payments.yaml policyengine_uk/tests/policy/baseline/household/income/throwaway_check_o.yaml policyengine_uk/tests/policy/baseline/gov/dwp/afip.yaml policyengine_uk/tests/policy/baseline/gov/gov_spending.yaml policyengine_uk/tests/policy/baseline/household/income/household_benefits.yaml policyengine_uk/tests/policy/baseline/household/income/hbai_negative_income.yaml policyengine_uk/tests/policy/baseline/household/income/winter_heating_payments_in_income.yaml policyengine_uk/tests/policy/reforms/parametric/hbai_council_tax_lvt.yaml policyengine_uk/tests/policy/reforms/parametric/basic_income/basic_income.yaml policyengine_uk/tests/policy/baseline/contrib/disability_basic_income/disability_basic_income.yaml policyengine_uk/tests/policy/baseline/household/income/household_income_decile_ahc.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_hbai_income_lists.py policyengine_uk/tests/test_throwaway_check_o.py policyengine_uk/tests/code_health/test_aggregation_lists.py policyengine_uk/tests/code_health/test_household_income_lists.py policyengine_uk/tests/test_household_benefits_properties.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_hbai_negative_income_properties.py policyengine_uk/tests/test_education_maintenance_allowance.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_measure.py policyengine_uk/tests/test_relative_poverty_median.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
