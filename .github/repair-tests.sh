#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dfe/targeted_childcare_entitlement policyengine_uk/tests/policy/baseline/gov/dwp/tax_credits -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_tax_credits_previous_year_income.py policyengine_uk/tests/test_tax_credits_statutory_pay.py policyengine_uk/tests/test_year_specific_inputs_uprating.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_best_start_foods_early_years.py policyengine_uk/tests/test_housing_benefit_wtc_disregard.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_tax_credit_boundaries.py policyengine_uk/tests/test_tax_credits_rounding.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
