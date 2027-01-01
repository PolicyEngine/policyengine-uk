#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_low_earners_pension_payment.py policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_state_pension_computed_export.py policyengine_uk/tests/test_war_disablement_pension_basic_rates.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_benefit_lists.py policyengine_uk/tests/test_pension_credit_earnings_disregard_properties.py policyengine_uk/tests/test_pension_tax_allowance_universal_credit.py policyengine_uk/tests/test_state_pension_split_storage.py policyengine_uk/tests/test_carer_benefits_war_widows_pension.py policyengine_uk/tests/test_pension_age_severe_disability_premium_properties.py policyengine_uk/tests/test_pension_credit_uprating.py policyengine_uk/tests/test_state_pension_dataset_years.py policyengine_uk/tests/test_winter_fuel_payment_charge_ceiling_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
