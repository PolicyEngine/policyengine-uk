#!/bin/bash
set -u
( uv run --no-sync python -m pytest -q --maxfail=30 -n 4 --dist worksteal policyengine_uk/tests/test_council_tax_reduction_hospital_applicant.py policyengine_uk/tests/test_benefit_cap_and_ctr_pension_age_properties.py policyengine_uk/tests/test_carers_allowance_earnings_limit_projection.py policyengine_uk/tests/test_council_tax_reduction_claimant_properties.py policyengine_uk/tests/test_council_tax_reduction_pensioner_unlisted_carers.py policyengine_uk/tests/test_dataset_export_later_inputs.py policyengine_uk/tests/test_input_carry_over.py policyengine_uk/tests/test_removed_carer_premium_parameter.py policyengine_uk/tests/test_student_loan_repayment_income.py ) > out0.txt 2>&1 & p0=$!
rc=0
wait $p0 || rc=1
echo "@@@@ 0"; grep -v "Warning\|^$" out0.txt | tail -90; echo "-- failures"; grep -a "^FAILED\|^E  \|Error: " out0.txt | head -60
echo "@@@@ end"; exit $rc
