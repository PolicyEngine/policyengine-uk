#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_benefit_unit_non_dependant_properties.py policyengine_uk/tests/test_joint_tenant_shared_non_dependant_properties.py policyengine_uk/tests/test_non_dependant_cycle_contracts.py policyengine_uk/tests/test_non_dependant_population_consistent_total.py policyengine_uk/tests/test_non_dependant_spousal_maintenance.py policyengine_uk/tests/test_housing_benefit_non_dep_history.py policyengine_uk/tests/test_uc_non_dep_deduction_dates.py policyengine_uk/tests/test_uc_non_dep_pension_credit.py policyengine_uk/tests/test_esa_income_non_dependants_simulation.py policyengine_uk/tests/test_householder_rent_facts_data.py policyengine_uk/tests/test_claimant_rent.py policyengine_uk/tests/test_household_head_agreement_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
