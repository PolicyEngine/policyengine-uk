#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_unit_non_dependant_properties.py policyengine_uk/tests/test_claimant_rent.py policyengine_uk/tests/test_council_tax_reduction_applicant_properties.py policyengine_uk/tests/test_council_tax_reduction_claimant_family_scheme_properties.py policyengine_uk/tests/test_council_tax_reduction_claimant_properties.py policyengine_uk/tests/test_household_head_agreement_properties.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_housing_benefit_minimum_joint_tenants.py policyengine_uk/tests/test_joint_tenant_shared_non_dependant_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
