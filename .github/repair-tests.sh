#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/household/income policyengine_uk/tests/policy/baseline/household/poverty policyengine_uk/tests/policy/baseline/gov/dwp/afip.yaml policyengine_uk/tests/policy/baseline/gov/gov_spending.yaml policyengine_uk/tests/policy/baseline/gov/dfe policyengine_uk/tests/policy/baseline/gov/ofgem/warm_home_discount.yaml policyengine_uk/tests/policy/reforms/parametric/hbai_council_tax_lvt.yaml policyengine_uk/tests/policy/reforms/parametric/basic_income -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/code_health/test_hbai_income_lists.py policyengine_uk/tests/code_health/test_aggregation_lists.py policyengine_uk/tests/code_health/test_household_income_lists.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_hbai_negative_income_properties.py policyengine_uk/tests/test_education_maintenance_allowance.py policyengine_uk/tests/test_relative_poverty_median.py policyengine_uk/tests/test_labour_supply_couples.py policyengine_uk/tests/test_labour_supply_dynamics_properties.py policyengine_uk/tests/test_childcare_grant.py policyengine_uk/tests/test_household_income_decile.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_measure.py policyengine_uk/tests/test_warm_home_discount_receipt.py policyengine_uk/tests/test_tax_credit_covid_support_payment.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
