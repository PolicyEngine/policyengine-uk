#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/household/income/hbai_income_payments.yaml policyengine_uk/tests/policy/baseline/household/income/hbai_negative_income.yaml policyengine_uk/tests/policy/baseline/household/income/winter_heating_payments_in_income.yaml policyengine_uk/tests/policy/baseline/gov/dwp/afip.yaml policyengine_uk/tests/policy/baseline/gov/gov_spending.yaml policyengine_uk/tests/policy/baseline/gov/dwp/widowed_parents_allowance.yaml policyengine_uk/tests/policy/baseline/gov/ofgem/warm_home_discount.yaml policyengine_uk/tests/policy/baseline/gov/treasury/energy_bills_rebate/energy_bills_rebate.yaml policyengine_uk/tests/policy/reforms/parametric/hbai_council_tax_lvt.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 policyengine_uk/tests/code_health/test_hbai_income_lists.py policyengine_uk/tests/code_health/test_household_income_lists.py policyengine_uk/tests/code_health/test_aggregation_lists.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_measure.py policyengine_uk/tests/test_childcare_grant.py policyengine_uk/tests/test_education_maintenance_allowance.py policyengine_uk/tests/test_hbai_negative_income_properties.py policyengine_uk/tests/test_labour_supply_couples.py policyengine_uk/tests/test_pawhp_household_income_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
