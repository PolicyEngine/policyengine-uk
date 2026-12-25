#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/support_for_mortgage_interest.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/legacy_award_readers policyengine_uk/tests/policy/baseline/finance/benefit/family/rent_liability.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/rent_liability_by_claim.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/rent_liability_joint_tenants_and_lodgers.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/LHA_joint_tenants_shared_non_dependant.yaml policyengine_uk/tests/policy/baseline/gov/dwp/legacy_means_tests/boarders_and_lodgers_non_dependants.yaml policyengine_uk/tests/policy/baseline/household/demographic/resolved_household_head.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_smi_last_probe.py policyengine_uk/tests/test_support_for_mortgage_interest_pence.py policyengine_uk/tests/test_support_for_mortgage_interest_non_dependants.py policyengine_uk/tests/test_support_for_mortgage_interest_is_not_income.py policyengine_uk/tests/test_excise_schedules.py policyengine_uk/tests/test_non_dependant_deduction_properties.py policyengine_uk/tests/test_non_dependant_cycle_contracts.py policyengine_uk/tests/test_joint_tenant_shared_non_dependant_properties.py policyengine_uk/tests/test_benefit_unit_non_dependant_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
