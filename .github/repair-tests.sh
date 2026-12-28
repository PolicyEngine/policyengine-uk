#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/hmrc/capital_gains_tax policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests policyengine_uk/tests/policy/baseline/gov/dwp/universal_credit policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap policyengine_uk/tests/policy/baseline/gov/dwp/pension_credit policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_capital_gains_projection.py policyengine_uk/tests/test_capital_gains_responses.py policyengine_uk/tests/test_capital_gains_tax_components.py policyengine_uk/tests/test_legacy_means_test_income_from_capital_properties.py policyengine_uk/tests/test_uc_income_tax_properties.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_marriage_allowance_election_reforms.py policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_social_under_occupancy.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
