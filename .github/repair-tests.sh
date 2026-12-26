#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/local_authorities/oxford/council_tax_reduction policyengine_uk/tests/policy/baseline/gov/social_security_scotland policyengine_uk/tests/policy/baseline/household/income/household_benefits.yaml policyengine_uk/tests/policy/baseline/gov/gov_spending.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit/pension_credit_carer_income.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_zz_reader_n.py policyengine_uk/tests/test_scottish_carer_supplement_award_weeks_properties.py policyengine_uk/tests/aggregate_impact/test_aggregate_impact_partition.py policyengine_uk/tests/code_health/test_household_benefits_in_government_spending.py policyengine_uk/tests/code_health/test_input_variable_definitions.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
