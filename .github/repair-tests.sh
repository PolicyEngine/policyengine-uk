#!/bin/bash
set -u
( uv run --no-sync policyengine-core test policyengine_uk/tests/policy/baseline/finance/benefit/carer_premium.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/applicable_income/housing_benefit_applicable_income_childcare_element.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/housing_benefit/non_dep_deduction/hospital_patient_over_52_weeks.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/rent_liability_by_claim.yaml policyengine_uk/tests/policy/baseline/finance/benefit/family/severe_disability_premium_joint_occupiers.yaml policyengine_uk/tests/policy/baseline/gov/local_authorities/council_tax_reduction/council_tax_reduction_pensioner_hospital_severe_disability_premium.yaml -c policyengine_uk ) > out0.txt 2>&1 & p0=$!
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_uprating_published.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_severe_disability_afcs_properties.py policyengine_uk/tests/test_uc_carer_element_award_properties.py ) > out1.txt 2>&1 & p1=$!
rc=0
wait $p0 || rc=1
wait $p1 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ 1"; grep -v "Warning\|^$" out1.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out1.txt | head -60
echo "@@@@ end"; exit $rc
