#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_pip_activity_descriptors.py policyengine_uk/tests/test_carer_overlapping_benefits_properties.py policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_cares_for_severely_disabled_person_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_child_disability_premium_properties.py policyengine_uk/tests/test_disable_simulated_benefits_benefit_cap.py policyengine_uk/tests/test_household_subset.py policyengine_uk/tests/test_input_dataframe_export.py policyengine_uk/tests/test_ni_pip_loss.py policyengine_uk/tests/test_recalculation_counts.py policyengine_uk/tests/test_removed_state_pension_age_parameters.py policyengine_uk/tests/test_severe_disability_hospital_patient.py policyengine_uk/tests/test_uc_responsible_carer_order.py policyengine_uk/tests/test_wtc_childcare_disabled_child.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
