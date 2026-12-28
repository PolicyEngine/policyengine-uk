#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/capital_valuation.yaml policyengine_uk/tests/policy/baseline/gov/dwp/capital_valuation_share_split.yaml policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests policyengine_uk/tests/policy/baseline/finance/benefit policyengine_uk/tests/policy/baseline/gov/local_authorities policyengine_uk/tests/policy/baseline/gov/hmrc/tax_free_childcare policyengine_uk/tests/policy/baseline/consumption/rent/householder_rent_facts.yaml policyengine_uk/tests/policy/baseline/gov/gov_spending.yaml policyengine_uk/tests/policy/baseline/gov/ofgem/warm_home_discount.yaml policyengine_uk/tests/policy/baseline/gov/ofgem/warm_home_discount_receipt.yaml policyengine_uk/tests/policy/baseline/gov/treasury/cost_of_living_support/cost_of_living_support_payment.yaml policyengine_uk/tests/policy/integration/entitledto_scenarios.yaml policyengine_uk/tests/policy/reforms/parametric/abolish_domestic_rates.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/code_health/test_parameters_have_references.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
