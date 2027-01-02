#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/social_security_scotland policyengine_uk/tests/policy/baseline/finance/benefit/family/esa_income/esa_income_severe_disability_premium.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/income_support/legacy_premiums.yaml policyengine_uk/tests/policy/baseline/gov/dwp/benefit_cap/housing_benefit_war_widows_pension.yaml policyengine_uk/tests/policy/baseline/gov/dwp/pip_activity_points.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_family_premium_protected.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/younger_partner_applies.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_aa_annual.py policyengine_uk/tests/test_council_esa_components.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_housing_benefit_lha_hospital.py policyengine_uk/tests/test_pension_tax_allowance_properties.py policyengine_uk/tests/test_state_pension_age.py policyengine_uk/tests/test_uc_receiving_education_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
