#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_carer_income_properties.py policyengine_uk/tests/test_lha_uc_maximum.py policyengine_uk/tests/test_student_loan_unearned_income.py policyengine_uk/tests/test_uc_income_tax_properties.py policyengine_uk/tests/test_benefit_cap_and_ctr_pension_age_properties.py policyengine_uk/tests/test_council_tax_reduction_uc_deductions_properties.py policyengine_uk/tests/test_scottish_second_adult_rebate_steps.py policyengine_uk/tests/test_uc_deduction_flag_properties.py policyengine_uk/tests/test_uc_single_claim_properties.py policyengine_uk/tests/test_council_tax_reduction_claimant_family_scheme_properties.py policyengine_uk/tests/test_northern_ireland_benefit_cap_payment_properties.py policyengine_uk/tests/test_student_parent_inputs.py policyengine_uk/tests/test_uc_lcw_element.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
