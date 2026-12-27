#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_adjusted_net_income_pension_relief.py policyengine_uk/tests/test_carers_allowance_supplement.py policyengine_uk/tests/test_council_tax_reduction_pensioner_hospital_unstated_benefit.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_legacy_award_readers_properties.py policyengine_uk/tests/test_ni_scale_equivalence.py policyengine_uk/tests/test_parental_pay_eligibility.py policyengine_uk/tests/test_pension_credit_carer_income_properties.py policyengine_uk/tests/test_pensioner_payment_qualifying_week.py policyengine_uk/tests/test_plan_2_interest_income.py policyengine_uk/tests/test_student_loan_balance_uprating.py policyengine_uk/tests/test_student_loan_thresholds_from_2027.py policyengine_uk/tests/test_support_for_mortgage_interest_owners.py policyengine_uk/tests/test_uc_statutory_pay_properties.py policyengine_uk/tests/test_uc_responsible_carer_order.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
