#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_housing_benefit_pension_age_cohorts.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_joint_rent_repair.py policyengine_uk/tests/test_lha_freeze.py policyengine_uk/tests/test_marriage_allowance_election_branches.py policyengine_uk/tests/test_non_dependant_cycle_contracts.py policyengine_uk/tests/test_part_2_capital_income_properties.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
