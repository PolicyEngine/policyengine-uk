#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_council_tax_benefit_sources.py policyengine_uk/tests/test_council_tax_reduction_miscellaneous_relief_integration.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py policyengine_uk/tests/test_disable_simulated_benefits.py policyengine_uk/tests/test_household_head_agreement_properties.py policyengine_uk/tests/test_linked_hospital_stays.py policyengine_uk/tests/test_overseas_property_loss.py policyengine_uk/tests/test_pension_credit_unclaimed_state_pension.py policyengine_uk/tests/test_scottish_student_ctr.py policyengine_uk/tests/test_trading_loss_properties.py policyengine_uk/tests/test_zero_tariff_income_step.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
