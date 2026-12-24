#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/family/severe_disability_commercial_premiums.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income policyengine_uk/tests/policy/baseline/household/demographic/uc_carer_element_carer_test.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction policyengine_uk/tests/policy/baseline/gov/social_security_scotland policyengine_uk/tests/code_health -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_joint_tenant_shared_non_dependant_properties.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_rent_of_sharers_boarders_and_lodgers_properties.py policyengine_uk/tests/test_severe_disability_premium_properties.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_council_tax_reduction_claimant_family_scheme_properties.py policyengine_uk/tests/test_housing_benefit_earnings_disregard_properties.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_severe_disability_afcs_properties.py policyengine_uk/tests/test_benefit_uprating_published.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
