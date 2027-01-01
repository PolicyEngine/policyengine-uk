#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_basic_income_means_tests.py policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_carers_allowance_class_1_precision.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_esa_income_abolition_properties.py policyengine_uk/tests/test_gift_aid_means_tests.py policyengine_uk/tests/test_housing_benefit_pension_age_cohorts.py policyengine_uk/tests/test_income_support_esa_entered_directly.py policyengine_uk/tests/test_legacy_carer_premium_properties.py policyengine_uk/tests/test_pension_credit_blind_child.py policyengine_uk/tests/test_pension_credit_housing_costs.py policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py policyengine_uk/tests/test_pension_credit_war_pension_properties.py policyengine_uk/tests/test_removed_state_pension_age_parameters.py policyengine_uk/tests/test_uc_carer_element_award_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
