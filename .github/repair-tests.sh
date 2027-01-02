#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_carer_exemption_properties.py policyengine_uk/tests/test_disable_simulated_benefits_benefit_cap.py policyengine_uk/tests/test_scottish_child_payment_tax_credits.py policyengine_uk/tests/test_uc_childcare_work_condition_properties.py policyengine_uk/tests/test_uc_debt_deductions_after_an_edit.py policyengine_uk/tests/test_uc_employed_earnings_parental_pay.py policyengine_uk/tests/test_uc_housing_18_to_21.py policyengine_uk/tests/test_uc_minimum_income_floor_properties.py policyengine_uk/tests/test_uc_property_capital.py policyengine_uk/tests/test_uc_renter_exemption_properties.py policyengine_uk/tests/test_uc_september_scottish_reduction.py policyengine_uk/tests/test_uc_transitional_protection.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
