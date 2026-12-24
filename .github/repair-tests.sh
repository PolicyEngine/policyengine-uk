#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/social_security_scotland policyengine_uk/tests/policy/baseline/finance/benefit/family/LHA_cannot_share_bedroom.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/LHA_claimant_composition.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/LHA_bedroom_history.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/housing_benefit_lha_category.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/non_dep_deduction policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit_LHA_bedroom_dates.yaml policyengine_uk/tests/policy/baseline/gov/dwp/enhanced_disability_premium.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/legacy_claimant_non_dep_exemption.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/applicant_or_partner.yaml policyengine_uk/tests/policy/integration/uc_afip_housing_contribution.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_afip_housing_contribution_properties.py policyengine_uk/tests/test_housing_benefit_lha_bedroom_dates.py policyengine_uk/tests/code_health/test_changelog_fragments.py policyengine_uk/tests/test_claimant_or_partner_documentation.py policyengine_uk/tests/test_parameter_metadata.py policyengine_uk/tests/test_parameter_descriptions.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
