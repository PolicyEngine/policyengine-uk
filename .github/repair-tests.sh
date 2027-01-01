#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_carers_allowance_care_charges.py policyengine_uk/tests/test_carers_allowance_earnings_taper.py policyengine_uk/tests/test_child_benefit_entered_payer.py policyengine_uk/tests/test_consumption_vat_split.py policyengine_uk/tests/test_director_birthday.py policyengine_uk/tests/test_entered_couple_age_gap.py policyengine_uk/tests/test_hospital_carer_order.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_scottish_carer_supplement_uprating.py policyengine_uk/tests/test_state_pension_split_periods.py policyengine_uk/tests/test_state_pension_split_type.py policyengine_uk/tests/test_uc_responsible_carer_order.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
