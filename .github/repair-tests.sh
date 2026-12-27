#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_carer_additional_person.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_benefit_lists.py policyengine_uk/tests/test_crossed_national_insurance_thresholds.py policyengine_uk/tests/test_housing_benefit_hospital_severe_disability_premium.py policyengine_uk/tests/test_land_transaction_tax_before_2018.py policyengine_uk/tests/test_ni_pip_loss.py policyengine_uk/tests/test_parental_pay_carry.py policyengine_uk/tests/test_payee_support_component.py policyengine_uk/tests/test_pensioner_cost_of_living_payment.py policyengine_uk/tests/test_plan_2_higher_interest_threshold.py policyengine_uk/tests/test_statutory_parental_pay_calculated.py policyengine_uk/tests/test_student_loan_tax_return.py policyengine_uk/tests/test_support_for_mortgage_interest_non_dependants.py policyengine_uk/tests/test_uc_employed_earnings_parental_pay.py policyengine_uk/tests/test_supplied_inputs.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
