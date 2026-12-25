#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit policyengine_uk/tests/policy/baseline/finance/benefit/family/income_support policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit_pension_age_means_test.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/allowances/personal_allowance.yaml policyengine_uk/tests/policy/baseline/gov/hmrc/income_tax/historical_2015_parameters.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_personal_allowance_born_before_1938.py policyengine_uk/tests/test_income_tax_2015_parameters.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/code_health/test_parameters_have_references.py policyengine_uk/tests/code_health/test_uprating_declarations.py policyengine_uk/tests/code_health/test_variables.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/test_pension_credit_notional_class2.py policyengine_uk/tests/test_cps_marriage_allowance_readers.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
