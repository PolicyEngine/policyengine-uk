#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dhsc policyengine_uk/tests/policy/baseline/gov/gov_spending.yaml policyengine_uk/tests/policy/baseline/gov/social_security_scotland/best_start_foods.yaml policyengine_uk/tests/policy/baseline/household/income/household_benefits.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/oxford -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_healthy_start_supplied_amounts.py policyengine_uk/tests/test_program_registry.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_gov_spending_properties.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py policyengine_uk/tests/code_health/test_household_benefits_in_government_spending.py policyengine_uk/tests/code_health/test_household_income_lists.py policyengine_uk/tests/code_health/test_input_variable_definitions.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_docs_toc.py policyengine_uk/tests/code_health/test_no_generic_child_adult_flags.py policyengine_uk/tests/code_health/test_changelog_fragments.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
