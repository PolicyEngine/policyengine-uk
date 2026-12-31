#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_contributory_esa_assessed_award.py policyengine_uk/tests/test_council_tax_reduction_claimant_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_council_tax_reduction_prescribed_benefits_properties.py policyengine_uk/tests/test_council_tax_reduction_young_person_properties.py policyengine_uk/tests/test_esa_income_held_outside_award.py policyengine_uk/tests/test_esa_permitted_work_nlw_reforms.py policyengine_uk/tests/test_housing_benefit_accommodation_dates.py policyengine_uk/tests/test_housing_benefit_family_premium_properties.py policyengine_uk/tests/test_housing_benefit_lha_order_properties.py policyengine_uk/tests/test_housing_benefit_protected_allowance_uprating.py policyengine_uk/tests/test_housing_benefit_universal_credit_passport_properties.py policyengine_uk/tests/test_oxford_council_tax_reduction_band_limits.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
