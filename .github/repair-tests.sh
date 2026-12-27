#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_budget_programs.py policyengine_uk/tests/test_cost_of_living_payment_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_disable_simulated_benefits_carers.py policyengine_uk/tests/test_joint_rent_measured_limits.py policyengine_uk/tests/test_ni_disability_mitigation.py policyengine_uk/tests/test_non_dependant_by_rent.py policyengine_uk/tests/test_parental_pay_periods.py policyengine_uk/tests/test_pension_credit_prescribed_benefits_properties.py policyengine_uk/tests/test_plan_2_answers.py policyengine_uk/tests/test_plan_5_repayment_start_properties.py policyengine_uk/tests/test_student_loan_interest_published.py policyengine_uk/tests/test_student_loan_unearned_income.py policyengine_uk/tests/test_support_for_mortgage_interest_pence.py policyengine_uk/tests/test_young_carer_grant.py policyengine_uk/tests/test_old_national_insurance_paths_unused.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
