#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_carer_trading_reform.py policyengine_uk/tests/test_carers_allowance_mixed_earnings_precision.py policyengine_uk/tests/test_council_tax_reduction_child_benefit_properties.py policyengine_uk/tests/test_council_tax_reduction_maintenance_wpa.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py policyengine_uk/tests/test_enhanced_disability_premium_properties.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_severe_disability_hospital_patient.py policyengine_uk/tests/test_dataset_export_later_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
