#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit/part_2_capital_income.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/part_2_capital_income.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/scottish_carer_supplement.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/part_2_capital_income.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py policyengine_uk/tests/test_tax_credits_state_pension_step_one_properties.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_carer_support_payment.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
