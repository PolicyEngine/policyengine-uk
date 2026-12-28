#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_housing_benefit_accommodation_take_up_data_built.py policyengine_uk/tests/test_housing_benefit_protected_allowance_uprating.py policyengine_uk/tests/test_joint_rent_repair.py policyengine_uk/tests/test_non_dependant_by_rent.py policyengine_uk/tests/test_pension_contribution_deduction_rate_properties.py policyengine_uk/tests/test_savings_credit_eligibility.py policyengine_uk/tests/test_uc_qualifying_young_person_neutralised_benefits.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
