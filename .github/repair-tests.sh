#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_carers_allowance_class_1_precision.py policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_council_tax_reduction_pension_credit_properties.py policyengine_uk/tests/test_council_tax_reduction_severe_disability_family.py policyengine_uk/tests/test_energy_bills_rebate_council_tax_reduction_properties.py policyengine_uk/tests/test_housing_benefit_earnings_disregard_properties.py policyengine_uk/tests/test_housing_benefit_meal_claimant.py policyengine_uk/tests/test_housing_benefit_savings_credit_disregard_properties.py policyengine_uk/tests/test_legacy_carer_premium_properties.py policyengine_uk/tests/test_removed_carer_premium_parameter.py policyengine_uk/tests/test_uc_responsible_carer_order.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
