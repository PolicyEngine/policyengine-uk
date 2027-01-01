#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_uc_mixed_periods.py policyengine_uk/tests/test_council_tax_disabled_band_reduction.py policyengine_uk/tests/test_disable_simulated_benefits_benefit_cap.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_oxford_council_tax_reduction_universal_credit_properties.py policyengine_uk/tests/test_severe_disability_addition_properties.py policyengine_uk/tests/test_uc_carer_element_award_properties.py policyengine_uk/tests/test_uc_company_override_properties.py policyengine_uk/tests/test_uc_disabled_child_addition_properties.py policyengine_uk/tests/test_uc_first_reclaim.py policyengine_uk/tests/test_uc_housing_18_to_21.py policyengine_uk/tests/test_uc_legacy_closure_properties.py policyengine_uk/tests/test_uc_property_capital_mock.py policyengine_uk/tests/test_uc_reg_60a_working_tax_credit_properties.py policyengine_uk/tests/test_uc_state_pension_properties.py policyengine_uk/tests/test_uc_uplift_deductions.py policyengine_uk/tests/test_wtc_disabled_worker.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
