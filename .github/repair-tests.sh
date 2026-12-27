#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit_LHA_bedroom_dates.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/LHA.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/LHA_bedroom_history.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/LHA_cannot_share_bedroom.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/LHA_claimant_composition.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/LHA_joint_tenants_shared_non_dependant.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/LHA_other_families_children_and_additional_bedrooms.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/LHA_young_person_bedroom.yaml policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
