#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_benefit_cap_uc_and_hb_properties.py policyengine_uk/tests/test_carer_support_payment_education_couples.py policyengine_uk/tests/test_carers_allowance_earnings_taper.py policyengine_uk/tests/test_council_tax_reduction_tax_deduction_properties.py policyengine_uk/tests/test_esa_income_non_dependants_simulation.py policyengine_uk/tests/test_hospital_carer_order.py policyengine_uk/tests/test_income_support_direct_inputs.py policyengine_uk/tests/test_income_support_spousal_maintenance.py policyengine_uk/tests/test_payroll_report_with_other_income.py policyengine_uk/tests/test_pension_credit_child_amount_tax_credit_properties.py policyengine_uk/tests/test_pension_credit_income_losses.py policyengine_uk/tests/test_pension_credit_tax_branch_reuse.py policyengine_uk/tests/test_qualifying_young_person_income_support_properties.py policyengine_uk/tests/test_state_pension_age.py policyengine_uk/tests/test_winter_fuel_payment_charge_means_tests_properties.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
