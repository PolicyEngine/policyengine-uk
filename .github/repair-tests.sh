#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/gov/dwp/enhanced_disability_premium.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/severe_disability_premium.yaml policyengine_uk/tests/policy/baseline/gov/dwp/housing_benefit/support_component.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/enhanced_disability_premium.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/claimant_family_scheme.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/housing_benefit_applicable_amount.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/hospital_severe_disability_premium.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/foster_spare_bedroom.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_disability_awards_open_other_rules.py policyengine_uk/tests/test_housing_benefit_family_premium_properties.py policyengine_uk/tests/test_hb_esa_claims.py policyengine_uk/tests/test_award_boundaries.py policyengine_uk/tests/test_sda_overlapping_benefits.py policyengine_uk/tests/test_income_support_benefits_counted.py policyengine_uk/tests/test_uc_childcare_charges.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_wtc_partner_exception.py policyengine_uk/tests/test_contributory_esa_assessed_award.py policyengine_uk/tests/test_social_under_occupancy.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
